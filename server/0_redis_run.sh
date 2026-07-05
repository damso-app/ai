#!/usr/bin/env bash

set -euo pipefail

damso_ai_network="damso-ai-net"
damso_redis_name="damso-redis"
damso_redis_image="redis:7-alpine"
damso_redis_port="6379"

docker network inspect "$damso_ai_network" >/dev/null 2>&1 || \
  docker network create "$damso_ai_network" >/dev/null

if docker ps -a --format '{{.Names}}' | grep -qx "$damso_redis_name"; then
  redis_ports="$(docker inspect "$damso_redis_name" --format '{{json .NetworkSettings.Ports}}' 2>/dev/null || true)"
  if echo "$redis_ports" | grep -q 'HostPort'; then
    echo "Recreating $damso_redis_name without host port publishing..."
    docker rm -f "$damso_redis_name" >/dev/null
  fi
fi

if docker ps -a --format '{{.Names}}' | grep -qx "$damso_redis_name"; then
  docker start "$damso_redis_name" >/dev/null
  docker network connect "$damso_ai_network" "$damso_redis_name" >/dev/null 2>&1 || true
else
  docker run -d \
    --name "$damso_redis_name" \
    --network "$damso_ai_network" \
    "$damso_redis_image" \
    redis-server --appendonly yes >/dev/null
fi

echo "Redis is running: redis://$damso_redis_name:$damso_redis_port/0"
echo "Redis is only exposed inside Docker network: $damso_ai_network"
