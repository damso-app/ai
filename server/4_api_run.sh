#!/usr/bin/env bash

set -euo pipefail

export DAMSO_AI_QUEUE_BACKEND="${DAMSO_AI_QUEUE_BACKEND:-redis}"
export DAMSO_REDIS_URL="${DAMSO_REDIS_URL:-redis://damso-redis:6379/0}"
export DAMSO_REDIS_PREFIX="${DAMSO_REDIS_PREFIX:-damso:ai}"
export DAMSO_AI_START_EMBEDDED_WORKER="${DAMSO_AI_START_EMBEDDED_WORKER:-true}"
export DAMSO_STT_MODEL="${DAMSO_STT_MODEL:-/workspace/source/models/faster-whisper-large-v3-turbo}"
export DAMSO_STT_DEVICE="${DAMSO_STT_DEVICE:-cuda}"
export DAMSO_STT_COMPUTE_TYPE="${DAMSO_STT_COMPUTE_TYPE:-float16}"
export DAMSO_WHISPER_NUM_WORKERS="${DAMSO_WHISPER_NUM_WORKERS:-8}"
export DAMSO_AI_WORKER_CONCURRENCY="${DAMSO_AI_WORKER_CONCURRENCY:-2}"

cd /workspace
uvicorn api.main:app --host 0.0.0.0 --port 8000
