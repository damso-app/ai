#!/usr/bin/env bash

set -euo pipefail

funnel_port="${DAMSO_AI_FUNNEL_PORT:-443}"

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

echo "Stopping Tailscale Funnel on HTTPS port ${funnel_port}."
"${tailscale_cmd[@]}" funnel --https="${funnel_port}" off
echo
echo "Current Funnel status:"
"${tailscale_cmd[@]}" funnel status || true
