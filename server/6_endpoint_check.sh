#!/usr/bin/env bash

set -euo pipefail

api_port="${DAMSO_AI_API_PORT:-8000}"
tailscale_ip="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
tailscale_dns="$(tailscale status --json 2>/dev/null | python3 -c 'import json,sys; raw=sys.stdin.read(); data=json.loads(raw) if raw.strip() else {}; print((data.get("Self") or {}).get("DNSName", ""))' | sed 's/[.]$//' || true)"

if [ -z "$tailscale_ip" ]; then
  echo "Tailscale IPv4 was not found. Check 'tailscale status' on the host."
  exit 1
fi

base_url="http://$tailscale_ip:$api_port"

echo "DAMSO AI API endpoint:"
echo "$base_url"
echo
echo "Health:"
echo "$base_url/api/v1/ai/health"
echo
echo "Main async job endpoints:"
echo "POST $base_url/api/v1/ai/jobs"
echo "GET  $base_url/api/v1/ai/jobs/{job_id}"
echo
echo "Direct AI endpoints:"
echo "POST $base_url/api/v1/ai/stt/transcribe"
echo "POST $base_url/api/v1/ai/stt/transcribe-file"
echo "POST $base_url/api/v1/ai/questions/recommend"
echo
echo "Health check response:"
curl -fsS "$base_url/api/v1/ai/health"
echo

if [ -n "$tailscale_dns" ]; then
  echo
  echo "Tailscale Funnel HTTPS endpoint, if enabled:"
  echo "https://$tailscale_dns"
  echo "GET  https://$tailscale_dns/api/v1/ai/health"
  echo "POST https://$tailscale_dns/api/v1/ai/jobs"
fi
