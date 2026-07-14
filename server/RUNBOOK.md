# DAMSO AI 운영 Runbook

이 문서는 `damso-ai` 컨테이너 안에서 API와 worker를 Redis queue 기반으로 운영할 때의 장애 대응 기준이다. 앱서버/프론트엔드 저장소는 다루지 않는다.

## 기본 토폴로지

```text
웹서버
-> POST /api/v1/ai/jobs
-> damso-ai FastAPI: enqueue/polling only
-> damso-redis queue
-> damso-ai worker: mediaUrl download, AI-002~AI-011 processing
-> editedVideoUploadUrl raw PUT upload
-> callbackUrl POST
```

## 프로세스 분리 실행

API 프로세스:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/10_api_run_prod.sh
```

Worker 프로세스:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/11_worker_run_prod.sh
```

운영에서는 `DAMSO_AI_START_EMBEDDED_WORKER=false`가 기본이다. API는 job enqueue와 polling만 담당하고, worker가 Redis queue를 소비한다.

## Redis 장애

증상:

- `POST /api/v1/ai/jobs`가 500으로 실패한다.
- worker log에 Redis connection 오류가 반복된다.

조치:

```bash
docker ps --filter name=damso-redis
docker logs --tail=100 damso-redis
docker restart damso-redis
```

Redis 복구 후 worker를 재시작한다. Redis는 queue/polling cache이며 최종 상태의 주인은 웹서버 DB `ai_jobs`가 되어야 한다.

## API/Funnel Health 단기 자동 복구

증상:

- `GET /api/v1/ai/health`는 로컬에서 정상인데 public Funnel HTTPS가 TLS 오류로 실패한다.
- 백엔드에서 일시적으로 AI 서버 연결 실패가 발생한다.
- `damso-ai`, `damso-redis` 컨테이너 또는 컨테이너 내부 API 프로세스 상태를 빠르게 점검해야 한다.

1회 점검 및 복구:

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
bash 12_health_watchdog.sh --once
```

반복 감시:

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
DAMSO_WATCHDOG_INTERVAL_SEC=30 bash 12_health_watchdog.sh --loop
```

복구 순서:

1. `damso-redis` 컨테이너 실행 여부 확인 및 `docker start`
2. `damso-ai` 컨테이너 실행 여부 확인 및 `docker start`
3. 컨테이너 내부 `uvicorn api.main:app` 프로세스 확인 및 재시작
4. 로컬 `http://127.0.0.1:8000/api/v1/ai/health` 확인
5. public Funnel `https://<tailscale-dns>/api/v1/ai/health` 확인
6. public Funnel만 실패하면 `tailscaled` 재시작 후 Funnel 설정 재적용

운영 안정화를 위해 이 스크립트는 systemd timer, cron, supervisor 중 하나로 상시 실행하는 것을 권장한다.

## Trailing Slash Redirect 방지

표준 endpoint는 trailing slash 없는 형태다.

```text
POST /api/v1/ai/jobs
GET  /api/v1/ai/jobs/{jobId}
POST /api/v1/ai/jobs/{jobId}/cancel
```

백엔드 retry나 HTTP client 설정으로 slash가 붙어도 307 redirect가 발생하지 않도록 아래 경로도 같은 handler에서 처리한다.

```text
POST /api/v1/ai/jobs/
GET  /api/v1/ai/jobs/{jobId}/
POST /api/v1/ai/jobs/{jobId}/cancel/
```

## Worker 재시작

증상:

- polling에서 `workerHeartbeatAt`이 오래 갱신되지 않는다.
- job이 `processing`에서 장시간 멈춘다.

조치:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/11_worker_run_prod.sh
```

운영에서는 supervisor/systemd/docker compose로 worker 프로세스 자동 재시작을 붙인다.

## Callback 실패

증상:

- job은 `completed`지만 `callbackDelivery.delivered=false`다.
- 웹서버 DB에 clip 결과가 없다.

확인:

```bash
redis-cli -u "$DAMSO_REDIS_URL" LRANGE damso:ai:callbacks:failed 0 20
```

조치:

- 웹서버 callback endpoint와 `callbackToken`을 확인한다.
- 웹서버 복구 후 `GET /api/v1/ai/jobs/{jobId}?includeResult=true`로 결과를 복구 저장한다.
- 장기적으로 failed callback DLQ를 별도 replay worker로 재전송한다.

## GPU OOM

증상:

- faster-whisper 또는 ffmpeg 단계에서 CUDA OOM이 난다.
- worker가 죽거나 job이 `failed`로 끝난다.

조치:

```bash
nvidia-smi
export DAMSO_AI_WORKER_CONCURRENCY=1
export DAMSO_WHISPER_NUM_WORKERS=4
```

필요하면 `computeType=float16`, 짧은 영상 제한, queue priority를 적용한다.

## Storage Download/Upload 실패

원본 다운로드 실패:

- `mediaUrl` 만료 여부 확인
- `DAMSO_MEDIA_URL_ALLOWED_HOSTS` allowlist 확인
- `DAMSO_MEDIA_ALLOWED_CONTENT_TYPES` 확인
- 파일 크기/길이 제한 확인

가공 영상 업로드 실패:

- `editedVideoUploadUrl` 만료 여부 확인
- raw `PUT` URL인지 확인
- `editedVideoContentType=video/mp4`가 서명 조건과 일치하는지 확인
- `requireEditedVideoUpload=true`이면 업로드 실패가 job 실패로 처리된다.

## 취소와 Timeout

취소:

```bash
curl -X POST "$AI_SERVER_API_BASE/jobs/{jobId}/cancel" \
  -H "X-Damso-AI-Key: $DAMSO_AI_API_KEY"
```

Timeout:

- job별 `timeoutSeconds`를 보낼 수 있다.
- 기본값은 `DAMSO_AI_JOB_TIMEOUT_SEC`다.

## 관측성 보강 항목

- `traceId`를 웹서버에서 생성해 job 생성 payload에 넣는다.
- polling response의 `workerHeartbeatAt`, `callbackDelivery`, `timing`을 로그로 남긴다.
- GPU metric, callback delivery metric, 단계별 latency metric은 별도 수집기가 필요하다.
