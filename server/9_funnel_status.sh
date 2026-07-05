#!/usr/bin/env bash

set -euo pipefail

api_port="${DAMSO_AI_API_PORT:-8000}"

if ! command -v tailscale >/dev/null 2>&1; then
  echo "tailscale CLI was not found on this host."
  exit 1
fi

tailscale_ip="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
dns_name="$(tailscale status --json | python3 -c 'import json,sys; data=json.load(sys.stdin); print((data.get("Self") or {}).get("DNSName", ""))' | sed 's/[.]$//')"

echo "Private tailnet endpoint:"
if [ -n "$tailscale_ip" ]; then
  echo "http://${tailscale_ip}:${api_port}"
else
  echo "Tailscale IPv4 was not found."
fi

echo
echo "Funnel endpoint:"
if [ -n "$dns_name" ]; then
  echo "https://${dns_name}"
else
  echo "Tailscale DNS name was not found."
fi

echo
echo "Funnel status:"
tailscale funnel status || true
