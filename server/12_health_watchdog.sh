#!/usr/bin/env bash

set -euo pipefail

api_container="${DAMSO_AI_CONTAINER_NAME:-damso-ai}"
redis_container="${DAMSO_REDIS_CONTAINER_NAME:-damso-redis}"
api_host="${DAMSO_AI_LOCAL_API_HOST:-127.0.0.1}"
api_port="${DAMSO_AI_API_PORT:-8000}"
funnel_port="${DAMSO_AI_FUNNEL_PORT:-443}"
api_script="${DAMSO_WATCHDOG_API_SCRIPT:-server/4_api_run.sh}"
interval_seconds="${DAMSO_WATCHDOG_INTERVAL_SEC:-30}"
mode="${1:---once}"

tailscale_cmd=(tailscale)
if [ "$(id -u)" -ne 0 ] && sudo -n true >/dev/null 2>&1; then
  tailscale_cmd=(sudo tailscale)
fi

log() {
  printf '[%s] %s\n' "$(date -Is)" "$*"
}

container_running() {
  local name="$1"
  [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null || true)" = "true" ]
}

ensure_container_running() {
  local name="$1"
  if container_running "$name"; then
    return 0
  fi
  log "Container '$name' is not running. Starting it."
  docker start "$name" >/dev/null
}

api_process_running() {
  docker exec "$api_container" bash -lc "pgrep -f 'uvicorn api.main:app' >/dev/null" >/dev/null 2>&1
}

start_api_process() {
  log "Starting DAMSO AI API inside '$api_container' with $api_script."
  docker exec -d "$api_container" bash -lc "cd /workspace && nohup bash '$api_script' >/tmp/damso_api_watchdog.log 2>&1 &"
}

local_health_url() {
  printf 'http://%s:%s/api/v1/ai/health' "$api_host" "$api_port"
}

public_dns_name() {
  tailscale status --json 2>/dev/null \
    | python3 -c 'import json,sys; raw=sys.stdin.read(); data=json.loads(raw) if raw.strip() else {}; print((data.get("Self") or {}).get("DNSName", ""))' \
    | sed 's/[.]$//'
}

public_health_url() {
  local explicit="${DAMSO_AI_PUBLIC_HEALTH_URL:-}"
  if [ -n "$explicit" ]; then
    printf '%s' "$explicit"
    return 0
  fi
  local dns_name
  dns_name="$(public_dns_name || true)"
  if [ -n "$dns_name" ]; then
    printf 'https://%s/api/v1/ai/health' "$dns_name"
  fi
}

curl_health() {
  local url="$1"
  [ -n "$url" ] && curl -fsS --max-time 8 "$url" >/dev/null
}

repair_funnel() {
  if ! command -v tailscale >/dev/null 2>&1; then
    log "tailscale CLI not found. Skipping Funnel repair."
    return 1
  fi

  log "Restarting tailscaled and re-applying Funnel ${funnel_port} -> http://${api_host}:${api_port}."
  if command -v systemctl >/dev/null 2>&1; then
    if [ "$(id -u)" -eq 0 ]; then
      systemctl restart tailscaled
    else
      sudo systemctl restart tailscaled
    fi
    sleep 3
  fi

  "${tailscale_cmd[@]}" funnel reset >/dev/null 2>&1 || true
  "${tailscale_cmd[@]}" funnel --bg --yes --https="$funnel_port" "${api_host}:${api_port}" >/dev/null
}

check_once() {
  ensure_container_running "$redis_container"
  ensure_container_running "$api_container"

  if ! api_process_running; then
    start_api_process
    sleep 3
  fi

  local local_url
  local_url="$(local_health_url)"
  if ! curl_health "$local_url"; then
    log "Local health failed: $local_url"
    if ! api_process_running; then
      start_api_process
      sleep 3
    fi
  fi

  if ! curl_health "$local_url"; then
    log "Local health is still failing. Check docker logs for '$api_container'."
    return 1
  fi
  log "Local health OK: $local_url"

  local public_url
  public_url="$(public_health_url || true)"
  if [ -z "$public_url" ]; then
    log "Public Funnel DNS was not found. Local API is healthy, skipping public check."
    return 0
  fi

  if curl_health "$public_url"; then
    log "Public Funnel health OK: $public_url"
    return 0
  fi

  log "Public Funnel health failed: $public_url"
  repair_funnel
  sleep 3

  if curl_health "$public_url"; then
    log "Public Funnel health recovered: $public_url"
    return 0
  fi

  log "Public Funnel health is still failing after repair: $public_url"
  return 1
}

case "$mode" in
  --once)
    check_once
    ;;
  --loop)
    while true; do
      check_once || true
      sleep "$interval_seconds"
    done
    ;;
  *)
    echo "Usage: $0 [--once|--loop]"
    exit 2
    ;;
esac
