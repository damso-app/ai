# AI Jobs

비동기 AI 작업을 위한 내부 queue와 worker 모듈이다.

## 역할

- `POST /api/v1/ai/jobs` 요청을 in-memory queue에 등록한다.
- background worker가 media input을 준비한 뒤 AI-002 STT를 실행한다.
- `includeDownstream=true`이면 AI-003~AI-009 pipeline 결과를 함께 만든다.
- 완료 또는 실패 상태를 `GET /api/v1/ai/jobs/{job_id}`에서 조회할 수 있게 저장한다.
- `callbackUrl`이 있으면 최종 job snapshot을 앱서버 callback endpoint로 전송한다.

## 현재 구현

- Redis-backed queue
- daemon background worker
- local `mediaPath`, HTTP/HTTPS signed `mediaUrl`, optional `s3://` download 지원
- Redis 기반 job request/result snapshot 저장
- memory queue fallback 지원

## 운영 전환 권장

- queue: Redis + RQ/Celery 또는 RabbitMQ
- worker: API container와 분리된 worker container
- state: 앱서버 DB의 `ai_jobs` 테이블
- media: Object Storage signed URL
- result delivery: callback + polling

Redis backend 실행 환경 변수:

```bash
DAMSO_AI_QUEUE_BACKEND=redis
DAMSO_REDIS_URL=redis://damso-redis:6379/0
DAMSO_REDIS_PREFIX=damso:ai
```

앱서버 DB의 `ai_jobs`가 최종 영속 상태의 주인이 되는 것을 권장한다. Redis는 queue와 빠른 polling snapshot 용도로 사용한다.
