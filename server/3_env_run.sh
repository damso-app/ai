#!/usr/bin/env bash

set -euo pipefail

# prod version
damso_ai_project_root_dir="/home/medisc/eiden/DAMSO-APP/ai"
# damso_ai_project_root_dir='../' # for development

damso_ai_docker_name="damso-ai"
damso_ai_docker_image_name="kor_med_qa_benchmark:latest"
damso_ai_env_file="$damso_ai_project_root_dir/.env"
damso_ai_api_port="8000"
damso_ai_network="damso-ai-net"

if [ ! -f "$damso_ai_env_file" ]; then
  echo "Missing env file: $damso_ai_env_file"
  exit 1
fi

docker network inspect "$damso_ai_network" >/dev/null 2>&1 || \
  docker network create "$damso_ai_network" >/dev/null

# dev version
docker run -dit \
  --gpus all \
  --shm-size=64g \
  --name "$damso_ai_docker_name" \
  --network "$damso_ai_network" \
  --env-file "$damso_ai_env_file" \
  -e DAMSO_AI_QUEUE_BACKEND=redis \
  -e DAMSO_REDIS_URL=redis://damso-redis:6379/0 \
  -e DAMSO_REDIS_PREFIX=damso:ai \
  -e DAMSO_STT_MODEL=/workspace/source/models/faster-whisper-large-v3-turbo \
  -e DAMSO_STT_DEVICE=cuda \
  -e DAMSO_STT_COMPUTE_TYPE=float16 \
  -e DAMSO_WHISPER_NUM_WORKERS=8 \
  -e DAMSO_AI_WORKER_CONCURRENCY=2 \
  -p "$damso_ai_api_port:$damso_ai_api_port" \
  -v "$damso_ai_project_root_dir:/workspace/" \
  -v /mnt/sdd/kor_med_opendataset/hg_cache:/workspace/source/models \
  "$damso_ai_docker_image_name"

# for deployment
# docker run -dit \
#   --gpus all \
#   --shm-size=64g \
#   --name "$damso_ai_docker_name" \
#   --network "$damso_ai_network" \
#   --env-file "$damso_ai_env_file" \
#   -e DAMSO_AI_QUEUE_BACKEND=redis \
#   -e DAMSO_REDIS_URL=redis://damso-redis:6379/0 \
#   -e DAMSO_REDIS_PREFIX=damso:ai \
#   -e DAMSO_STT_MODEL=/workspace/source/models/faster-whisper-large-v3-turbo \
#   -e DAMSO_STT_DEVICE=cuda \
#   -e DAMSO_STT_COMPUTE_TYPE=float16 \
#   -e DAMSO_WHISPER_NUM_WORKERS=8 \
#   -e DAMSO_AI_WORKER_CONCURRENCY=2 \
#   -p "$damso_ai_api_port:$damso_ai_api_port" \
#   -v "$damso_ai_project_root_dir:/workspace/" \
#   "$damso_ai_docker_image_name"
