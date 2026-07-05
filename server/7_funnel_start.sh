#!/usr/bin/env bash

set -euo pipefail

api_host="${DAMSO_AI_LOCAL_API_HOST:-127.0.0.1}"
api_port="${DAMSO_AI_API_PORT:-8000}"
funnel_port="${DAMSO_AI_FUNNEL_PORT:-443}"
target="${api_host}:${api_port}"

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale CLI was not found on this host."
  exit 1
fi

tailscale_cmd=(tailscale)
if [ "$(id -u)" -ne 0 ]; then
  if sudo -n true >/dev/null 2>&1; then
    tailscale_cmd=(sudo tailscale)
  fi
fi

if ! curl -fsS "http://${target}/api/v1/ai/health" >/dev/null; then
  echo "Local DAMSO AI API is not healthy at http://${target}/api/v1/ai/health"
  echo "Start the container and API server first:"
  echo "  bash /home/medisc/eiden/DAMSO-APP/ai/server/3_env_run.sh"
  echo "  docker exec -it damso-ai bash -lc 'cd /workspace && bash server/4_api_run.sh'"
  exit 1
fi

echo "Starting Tailscale Funnel:"
echo "  public HTTPS :${funnel_port} -> http://${target}"
"${tailscale_cmd[@]}" funnel --bg --yes --https="${funnel_port}" "${target}"

dns_name="$(tailscale status --json | python3 -c 'import json,sys; data=json.load(sys.stdin); print((data.get("Self") or {}).get("DNSName", ""))' | sed 's/[.]$//')"
if [ -z "$dns_name" ]; then
  echo "Funnel started, but could not read the Tailscale DNS name."
  tailscale funnel status
  exit 0
fi

base_url="https://${dns_name}"

echo
echo "DAMSO AI Funnel endpoint:"
echo "${base_url}"
echo
echo "Health:"
echo "GET ${base_url}/api/v1/ai/health"
curl -fsS "${base_url}/api/v1/ai/health"
echo
echo
echo "Async job endpoints:"
echo "POST ${base_url}/api/v1/ai/jobs"
echo "GET  ${base_url}/api/v1/ai/jobs/{job_id}"
echo
echo "For non-health endpoints, send one of these headers when DAMSO_AI_API_KEY or gateway_auth_token is set:"
echo "  Authorization: Bearer <token>"
echo "  X-Damso-AI-Key: <token>"
echo
echo "Current Funnel status:"
"${tailscale_cmd[@]}" funnel status
