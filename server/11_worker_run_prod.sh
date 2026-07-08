#!/usr/bin/env bash

set -euo pipefail

export DAMSO_AI_QUEUE_BACKEND="${DAMSO_AI_QUEUE_BACKEND:-redis}"
export DAMSO_REDIS_URL="${DAMSO_REDIS_URL:-redis://damso-redis:6379/0}"
export DAMSO_REDIS_PREFIX="${DAMSO_REDIS_PREFIX:-damso:ai}"
export DAMSO_AI_WORKER_CONCURRENCY="${DAMSO_AI_WORKER_CONCURRENCY:-1}"
export DAMSO_ALLOW_FILE_MEDIA_URL="${DAMSO_ALLOW_FILE_MEDIA_URL:-false}"
export DAMSO_AI_JOB_TIMEOUT_SEC="${DAMSO_AI_JOB_TIMEOUT_SEC:-900}"
export DAMSO_STT_MODEL="${DAMSO_STT_MODEL:-/workspace/source/models/faster-whisper-large-v3-turbo}"
export DAMSO_STT_DEVICE="${DAMSO_STT_DEVICE:-cuda}"
export DAMSO_STT_COMPUTE_TYPE="${DAMSO_STT_COMPUTE_TYPE:-float16}"
export DAMSO_WHISPER_NUM_WORKERS="${DAMSO_WHISPER_NUM_WORKERS:-8}"

cd /workspace
python -m source.jobs.worker_runner
