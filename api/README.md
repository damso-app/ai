# AI API 폴더

이 폴더는 AI 기능을 endpoint 형태로 보여주기 위한 예시 코드와 실행 세팅을 두는 공간이다.

## 역할

- `source/`에 구현된 AI 기능을 호출하는 얇은 endpoint 예시를 둔다.
- 로컬 테스트, 데모, 문서화를 위한 요청/응답 형태를 보여준다.
- 실제 서비스의 `/backend` 또는 `/frontend` 구현을 열람하거나 수정하지 않는다.
- endpoint 예시 코드는 `endpoints/` 하위에 기능별 파일로 나눈다.

## Endpoint Rule

인프라 라우팅 규칙에 맞춰 모든 AI 기능 endpoint는 아래 base prefix를 사용한다.

```text
/api/v1/ai/{기능}
```

## 예상 endpoint 예시

| Endpoint | 연결 기능 |
|---|---|
| `POST /api/v1/ai/questions/recommend` | 인터뷰 질문 추천 |
| `POST /api/v1/ai/jobs` | 운영 메인: `mediaUrl` 기반 비동기 AI 작업 생성 |
| `GET /api/v1/ai/jobs/{job_id}?includeResult=false` | 운영 메인: 상태/소요시간 polling |
| `GET /api/v1/ai/jobs/{job_id}` | callback 장애 시 결과 polling fallback |
| `POST /api/v1/ai/stt/transcribe` | 개발/재처리용 경로 기반 답변 영상 STT |
| `POST /api/v1/ai/stt/transcribe-file` | 개발/테스트용 업로드 파일 기반 답변 영상 STT |
| `POST /api/v1/ai/summary/generate` | 요약, 명대사, 감정 태그 생성 |
| `POST /api/v1/ai/quotes/extract` | 대표 명대사 추출 |
| `POST /api/v1/ai/keywords/emotion-tags` | 감정 태그/키워드 후보 생성 |
| `POST /api/v1/ai/questions/follow-up` | 후속 질문 추천 |
| `POST /api/v1/ai/safety/review` | 민감정보/공유 검토 |
| `POST /api/v1/ai/status/calculate` | 처리 상태 산출 |
| `POST /api/v1/ai/fourcut/metadata` | 인생네컷 메타데이터 생성 |
| `POST /api/v1/ai/fallback/result` | 실패 시 fallback 결과 생성 |
| `POST /api/v1/ai/overlay/subtitle` | 경로 기반 질문/자막 영상 오버레이 |
| `POST /api/v1/ai/overlay/subtitle-file` | 업로드 파일 기반 질문/자막 영상 오버레이 |

## 작성 규칙

- endpoint 코드는 AI 기능 확인용 예시로 작성한다.
- 실제 인증, DB, 배포 백엔드 연결은 이 폴더의 범위가 아니다.
- 요청/응답 스키마는 `documents/`의 기능명세를 따른다.

## 공통 입력 컨텍스트

모든 AI POST API는 기능별 입력과 함께 아래 필드를 공통으로 받는다.

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지"
}
```

각 API 응답은 저장과 추적을 위해 동일 값을 `interviewContext`에 포함한다.

## 실행

컨테이너 안의 `/workspace`에서 실행한다.

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

헬스 체크:

```bash
curl http://127.0.0.1:8000/api/v1/ai/health
```

컨테이너 내부 liveness 확인용으로 기존 `GET /health`도 유지한다.

## 인증

Funnel로 공개 HTTPS endpoint를 열 수 있으므로, 비-health API는 API 키 보호를 지원한다.

- `.env`에 `DAMSO_AI_API_KEY`가 있으면 그 값을 사용한다.
- `DAMSO_AI_API_KEY`가 없고 기존 `gateway_auth_token`이 있으면 그 값을 사용한다.
- 둘 다 없으면 로컬 개발 편의를 위해 인증을 강제하지 않는다.

요청 헤더는 둘 중 하나를 사용한다.

```text
Authorization: Bearer <token>
X-Damso-AI-Key: <token>
```

## 운영 권장 비동기 Job 흐름

앱서버가 영상 원본을 GCS에 업로드한 뒤, AI 서버에는 GCS signed download URL과 인터뷰 컨텍스트만 전달한다. 가공 영상이 필요하면 GCS signed PUT URL을 `editedVideoUploadUrl`로 함께 전달한다. AI 서버는 Redis queue에 작업을 넣고 즉시 `202 Accepted`를 반환한다. 원본 파일 multipart 업로드는 Postman/로컬 검증용으로만 사용한다.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "jobId": "ai_job_001",
    "answerId": "ans_001",
    "questionId": "q_001",
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지",
    "mediaUrl": "https://storage.googleapis.com/damso-videos/answers/ans_001.mov?X-Goog-Algorithm=...",
    "editedVideoUploadUrl": "https://storage.googleapis.com/damso-videos/answers/ans_001_edited.mp4?X-Goog-Algorithm=...",
    "mediaDurationSeconds": 39.9,
    "includeDownstream": true,
    "providerMode": "auto",
    "callbackUrl": "https://app.example.com/internal/ai/jobs/ai_job_001/complete"
  }'
```

생성 응답은 `timingPollUrl`, `estimatedTotalSeconds`, `estimatedRemainingSeconds`, `callbackRegistered`를 포함한다.

```json
{
  "jobId": "ai_job_001",
  "status": "queued",
  "progress": 0,
  "timingPollUrl": "/api/v1/ai/jobs/ai_job_001?includeResult=false",
  "resultDelivery": "callback+polling-fallback",
  "elapsedSeconds": 0,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 33.97,
  "callbackRegistered": true
}
```

앱서버는 아래 polling 호출로 소요시간만 갱신한다.

```bash
curl http://127.0.0.1:8000/api/v1/ai/jobs/ai_job_001?includeResult=false
```

`includeResult=false`이면 `result` 본문은 응답에서 제외된다. 완료/실패 결과 JSON은 `callbackUrl`로 POST되고, callback 장애 시에만 `includeResult=true` 또는 query 생략으로 결과 polling fallback을 사용한다.

로컬 구조 확인은 `file://` mediaUrl, `mediaPath`, `useMock`으로 할 수 있다.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "jobId": "ai_job_mock_001",
    "answerId": "ans_001",
    "questionId": "q_001",
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지",
    "mediaUrl": "file:///workspace/data/mock_data.mov",
    "includeDownstream": true,
    "useMock": true
  }'
```

## 기술 스택

- 현재 AI 서버: FastAPI, Redis-backed queue, background worker, GCS signed URL download, callback/polling.
- 운영 확장: worker를 API 프로세스에서 분리하고 Redis + RQ/Celery 또는 RabbitMQ 기반 worker queue로 확장.
- 영상 저장: GCS, signed URL, lifecycle policy.
- 앱서버 책임: `answers`, `video_clips`, `ai_jobs` DB 저장, 사용자 권한, callback 수신, 프론트 상태 API.
- AI 서버 책임: media download, AI-002~AI-009 pipeline 실행, fallback, callback 전송.
- 보안: AI 서버 private network 배치, App Server 전용 API key 또는 mTLS, callback token, short-lived signed URL.

Redis queue 실행 환경 변수:

```bash
export DAMSO_AI_QUEUE_BACKEND=redis
export DAMSO_REDIS_URL=redis://damso-redis:6379/0
export DAMSO_REDIS_PREFIX=damso:ai
```

API 프로세스 내부 worker를 끄고 별도 worker 프로세스를 쓸 때는 API 서버에 아래 값을 준다.

```bash
export DAMSO_AI_START_EMBEDDED_WORKER=false
```

질문 추천:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/questions/recommend \
  -H "Content-Type: application/json" \
  -d '{
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "아버지가 자녀에게 꼭 들려주고 싶은 가족 기억은 무엇인가요?",
    "receive_user": "최기섭",
    "receive_role": "아버지",
    "conversation": "둘째 아들: 아버지 요즘 저녁에 뭐 할 때 제일 편하세요? 아버지: 밥 먹고 나서 조용히 앉아 있을 때가 좋지.",
    "existingQuestions": ["요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?"]
  }'
```

토큰을 쓰지 않고 구조만 확인하려면 `"useMock": true`를 추가한다.

STT 구조 확인:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/stt/transcribe \
  -H "Content-Type: application/json" \
  -d '{
    "answerId": "ans_001",
    "questionId": "q_001",
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지",
    "mediaPath": "data/mock_data.mov",
    "language": "ko",
    "speakerHint": "최기섭(아버지)",
    "includeDownstream": true,
    "useMock": true
  }'
```

실제 영상/음성 파일을 multipart로 보내는 방식은 Postman/로컬 검증용이다. 운영에서는 앱서버가 Storage URL을 `POST /api/v1/ai/jobs`의 `mediaUrl`로 넘긴다.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/stt/transcribe-file \
  -F "file=@data/mock_data.mov" \
  -F "answerId=ans_001" \
  -F "questionId=q_001" \
  -F "send_user=최대현" \
  -F "send_role=둘째 아들" \
  -F "question=자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?" \
  -F "receive_user=최기섭" \
  -F "receive_role=아버지" \
  -F "language=ko" \
  -F "speakerHint=최기섭(아버지)" \
  -F "includeDownstream=true" \
  -F "providerMode=auto"
```

실제 STT는 `useMock`을 빼고 실행한다. 기본 provider mode는 `"auto"`이며 자막 싱크에 필요한 timestamp segment를 만들기 위해 local faster-whisper `/workspace/source/models/faster-whisper-large-v3-turbo`를 먼저 사용하고, 실패하면 OpenRouter `microsoft/mai-transcribe-1.5`로 fallback한다. OpenRouter STT는 전체 transcript 확인에는 유용하지만 현재 연동에서는 세밀한 segment가 부족하므로 자막 생성 기본 경로로 쓰지 않는다.

`includeDownstream` 기본값은 `true`다. 따라서 `/api/v1/ai/stt/transcribe` 또는 `/api/v1/ai/stt/transcribe-file` 한 번만 호출해도 응답의 `pipelineResults`에 AI-003~AI-009 결과가 함께 들어온다. STT 결과만 받고 싶으면 `"includeDownstream": false`를 보낸다.

```json
{
  "providerMode": "openrouter",
  "openrouterModel": "microsoft/mai-transcribe-1.5"
}
```

```json
{
  "providerMode": "faster-whisper",
  "modelName": "/workspace/source/models/faster-whisper-large-v3-turbo"
}
```

질문/자막 오버레이:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/ai/overlay/subtitle \
  -H "Content-Type: application/json" \
  -d '{
    "answerId": "ans_001",
    "questionId": "q_001",
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지",
    "mediaPath": "data/mock_data_v2.mp4",
    "outputPath": "tmp/AI-011-overlay-mock-data-v2.mp4",
    "runSttIfMissing": true,
    "providerMode": "auto",
    "segmentationMode": "namo-turn",
    "uploadToStorage": true,
    "storageProvider": "gcs",
    "storagePrefix": "damso-ai/overlays"
  }'
```

`segments`를 직접 넣으면 STT를 다시 돌리지 않고 해당 segment 기준으로 렌더링한다. `segments`가 비어 있고 `runSttIfMissing=true`이면 AI-002 STT를 먼저 실행한다. 질문은 검정 반투명 배경과 함께 영상 전체 구간 상단에 고정되고, 자막은 배경 없이 `captionSegments` 시간에 맞춰 하단에 표시된다. `segmentationMode` 기본값은 `namo-turn`이며 `none`, `pyannote`, `namo-turn`을 지원한다. `namo-turn`에서는 whisper STT와 Namo 모델 prewarm을 병렬로 시작한다. `pyannote`는 Hugging Face 모델 조건 동의가 필요하다.

`uploadToStorage=true`를 넣으면 생성된 mp4를 GCS에 업로드한다. GCP Storage bucket이 아직 없으면 `storage.uploaded=false`와 `skippedReason`이 응답에 포함된다. 나중에 `DAMSO_GCS_BUCKET`, `GOOGLE_APPLICATION_CREDENTIALS`, `DAMSO_GCS_PUBLIC_BASE_URL`을 채우면 같은 API로 `outputMediaUrl`이 반환된다.

LangChain output parser 경로를 테스트하려면 optional dependency 설치 후 `"parserMode": "langchain"`을 추가한다.

기본 provider mode는 `"auto"`다. 질문 추천 endpoint는 local EXAONE 7.8B를 먼저 사용하고, 실패하면 OpenRouter cloud model로 fallback한다.

provider를 직접 지정할 수도 있다.

```json
{
  "providerMode": "local",
  "localModel": "exaone-2.4b"
}
```

```json
{
  "providerMode": "cloud",
  "cloudModel": "nvidia/nemotron-3-ultra-550b-a55b:free"
}
```
