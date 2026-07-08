# AI Jobs

비동기 AI 작업을 위한 Redis queue와 worker 모듈이다.

## 역할

- `POST /api/v1/ai/jobs` 요청을 Redis queue에 등록한다.
- 운영 입력은 원본 파일 업로드가 아니라 GCS signed `mediaUrl`을 기준으로 한다.
- background worker가 media input을 준비한 뒤 AI-002 STT를 실행한다.
- `includeDownstream=true`이면 AI-003~AI-009 pipeline 결과를 함께 만든다.
- 앱서버는 `GET /api/v1/ai/jobs/{job_id}?includeResult=false`로 상태, 소요시간, 예상 남은 시간을 polling한다.
- `callbackUrl`이 있으면 완료/실패 시 최종 JSON 결과를 앱서버 callback endpoint로 전송한다.
- callback 실패나 누락 시에는 `GET /api/v1/ai/jobs/{job_id}`를 polling fallback으로 사용할 수 있다.

## 현재 구현

- Redis-backed queue
- daemon background worker
- HTTP/HTTPS GCS signed `mediaUrl`, optional `gs://`, 개발용 `file://`/`mediaPath` 지원
- Redis 기반 job request/result snapshot 저장
- callback retry 실패 시 Redis DLQ 기록
- job별 `timeoutSeconds`, `traceId`, worker heartbeat, cancel request 지원
- memory queue fallback 지원
- 동적 timing 필드 제공: `elapsedSeconds`, `processingElapsedSeconds`, `estimatedTotalSeconds`, `estimatedRemainingSeconds`

## 운영 전환 권장

- queue: Redis + RQ/Celery 또는 RabbitMQ
- worker: API container와 분리된 worker container
- state: 앱서버 DB의 `ai_jobs` 테이블
- media: GCS signed URL
- result delivery: callback-first + polling fallback

Redis backend 실행 환경 변수:

```bash
DAMSO_AI_QUEUE_BACKEND=redis
DAMSO_REDIS_URL=redis://damso-redis:6379/0
DAMSO_REDIS_PREFIX=damso:ai
DAMSO_AI_START_EMBEDDED_WORKER=false
DAMSO_AI_JOB_TIMEOUT_SEC=900
DAMSO_AI_ESTIMATE_BASE_SEC=20
DAMSO_AI_ESTIMATE_PER_MEDIA_SEC=0.35
DAMSO_ALLOW_FILE_MEDIA_URL=false
DAMSO_MEDIA_URL_ALLOWED_HOSTS=
DAMSO_MEDIA_ALLOWED_CONTENT_TYPES=video/mp4,video/quicktime,video/x-m4v,application/octet-stream
DAMSO_MEDIA_DOWNLOAD_MAX_BYTES=0
DAMSO_MEDIA_FILE_MAX_BYTES=0
DAMSO_MEDIA_MAX_DURATION_SEC=0
DAMSO_CALLBACK_TIMEOUT_SEC=10
DAMSO_CALLBACK_RETRY_COUNT=3
DAMSO_CALLBACK_RETRY_BACKOFF_SEC=1
```

앱서버 DB의 `ai_jobs`가 최종 영속 상태의 주인이 되는 것을 권장한다. Redis는 queue와 빠른 polling snapshot 용도로 사용한다.

## 운영 API 계약

앱서버는 원본 비디오를 GCS에 먼저 저장하고, AI 서버에는 GCS signed download URL만 전달한다. 가공 영상 저장이 필요하면 GCS signed PUT URL을 `editedVideoUploadUrl`로 전달한다.

```json
{
  "jobId": "ai_job_001",
  "answerId": "ans_001",
  "questionId": "q_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "mediaUrl": "https://storage.googleapis.com/damso-videos/answers/ans_001.mp4?X-Goog-Algorithm=...",
  "editedVideoUploadUrl": "https://storage.googleapis.com/damso-videos/answers/ans_001_edited.mp4?X-Goog-Algorithm=...",
  "mediaDurationSeconds": 39.9,
  "timeoutSeconds": 900,
  "traceId": "trace_ans_001",
  "includeDownstream": true,
  "providerMode": "auto",
  "callbackUrl": "https://app.example.com/internal/ai/jobs/ai_job_001/callback",
  "callbackToken": "server-issued-callback-token"
}
```

생성 응답은 `202 Accepted`이며 앱서버는 `timingPollUrl`을 주기적으로 호출한다.

```json
{
  "jobId": "ai_job_001",
  "status": "queued",
  "progress": 0,
  "timingPollUrl": "/api/v1/ai/jobs/ai_job_001?includeResult=false",
  "resultDelivery": "callback+polling-fallback",
  "elapsedSeconds": 0,
  "estimatedTotalSeconds": 34,
  "estimatedRemainingSeconds": 34,
  "callbackRegistered": true
}
```

Polling 응답에서 `includeResult=false`이면 `result` 본문은 제외되고 `hasResult`, `resultOmitted`, `timing`만 확인한다. 최종 AI 결과는 callback payload의 `result`에 포함된다.

취소가 필요하면 웹서버는 `POST /api/v1/ai/jobs/{jobId}/cancel`을 호출한다. queued job은 즉시 `canceled`가 되고, processing job은 다음 단계 경계에서 취소된다.

callback retry를 모두 실패하면 Redis `damso:ai:callbacks:failed` DLQ에 실패 기록이 남는다. 웹서버 장애 복구 후에는 `GET /api/v1/ai/jobs/{jobId}?includeResult=true`로 최종 결과를 복구 저장한다.
