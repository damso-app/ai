# 살아있는 회고록 AI API 기능명세서

## 1. 문서 목적

`살아있는 회고록` AI API의 현재 동작 기준 기능명세서다.

핵심 변경점:

- 모든 AI API endpoint는 인프라 라우팅 규칙에 따라 `/api/v1/ai/{기능}` 형태를 사용한다.
- 운영 권장 방식은 앱서버가 GCS에 원본 영상을 저장한 뒤 `POST /api/v1/ai/jobs`로 `mediaUrl`만 전달하는 구조다.
- 앱서버는 `GET /api/v1/ai/jobs/{job_id}?includeResult=false`로 소요시간/진행률을 polling하고, 완료 결과 JSON은 `callbackUrl`로 받는다.
- `AI-002 STT` API를 호출하면 STT 결과와 함께 AI-003~AI-009 후속 결과가 `pipelineResults`로 반환된다.
- STT 또는 후속 처리 실패 시 `pipelineResults`에 AI-008 실패 상태와 AI-010 fallback 결과가 반환된다.
- AI-011은 AI-002 STT segment를 기반으로 질문과 자막을 영상에 렌더링한다.
- 개별 AI API는 테스트, 재처리, 부분 갱신용으로 유지한다.

작업 범위:

- 이 문서는 `/ai` 폴더의 AI API만 다룬다.
- `/backend`, `/frontend` 폴더는 열람, 참조, 수정하지 않는다.
- 실제 인증, DB 저장, 서비스 라우팅 통합은 비범위다.

---

## 2. 공통 API 입력 컨텍스트

모든 AI POST API는 기능별 입력 외에 아래 5개 필드를 공통으로 받는다.

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지"
}
```

| Field | Type | Required | Description |
|---|---|---:|---|
| `send_user` | string | Y | 질문을 보내는 사용자 이름 |
| `send_role` | string | Y | 질문을 보내는 사용자의 가족 내 역할 |
| `question` | string | Y | 답변자가 응답할 질문 원문 |
| `receive_user` | string | Y | 질문을 받는 사용자 이름 |
| `receive_role` | string | Y | 질문을 받는 사용자의 가족 내 역할 |

모든 주요 응답은 저장과 추적을 위해 동일 값을 `interviewContext`에 포함한다.

---

## 3. API 목록

Base prefix:

```text
/api/v1/ai
```

배포 endpoint:

```text
Private tailnet: http://100.118.179.90:8000/api/v1/ai
Public Funnel:  https://eiden-main-gpu.tailf7cde3.ts.net/api/v1/ai
```

인증:

- `GET /api/v1/ai/health`는 로드밸런서/상태 확인용으로 인증 없이 호출 가능하다.
- 비-health API는 `.env`의 `DAMSO_AI_API_KEY` 또는 기존 `gateway_auth_token`이 설정되어 있으면 API key를 요구한다.
- 앱서버는 아래 헤더 중 하나를 사용한다.

```text
Authorization: Bearer <token>
X-Damso-AI-Key: <token>
```

| ID | Endpoint | Purpose | 기본 사용 여부 |
|---|---|---|---|
| AI-001 | `POST /api/v1/ai/questions/recommend` | 인터뷰 질문 추천 | 직접 호출 |
| JOB | `POST /api/v1/ai/jobs` | `mediaUrl` 기반 비동기 AI 작업 생성 | 운영 메인 |
| JOB | `GET /api/v1/ai/jobs/{job_id}?includeResult=false` | 소요시간/진행률 polling | 운영 메인 |
| JOB | `GET /api/v1/ai/jobs/{job_id}` | callback 장애 시 결과 polling fallback | 예외 대응 |
| AI-002 | `POST /api/v1/ai/stt/transcribe` | 경로 기반 STT + 후속 AI 일괄 처리 | 개발/재처리 |
| AI-002 | `POST /api/v1/ai/stt/transcribe-file` | 업로드 기반 STT + 후속 AI 일괄 처리 | 개발/테스트 |
| AI-003 | `POST /api/v1/ai/summary/generate` | 다이어리 요약 생성 | 부분 재처리 |
| AI-004 | `POST /api/v1/ai/quotes/extract` | 대표 명대사 추출 | 부분 재처리 |
| AI-005 | `POST /api/v1/ai/keywords/emotion-tags` | 감정 태그 생성 | 부분 재처리 |
| AI-006 | `POST /api/v1/ai/questions/follow-up` | 후속 질문 추천 | 부분 재처리 |
| AI-007 | `POST /api/v1/ai/safety/review` | 민감정보/공유 검토 | 부분 재처리 |
| AI-008 | `POST /api/v1/ai/status/calculate` | 처리 상태 산출 | 상태 계산 |
| AI-009 | `POST /api/v1/ai/fourcut/metadata` | 인생네컷 메타데이터 | 부분 재처리 |
| AI-010 | `POST /api/v1/ai/fallback/result` | 실패 시 fallback | 실패 처리 |
| AI-011 | `POST /api/v1/ai/overlay/subtitle` | 경로 기반 질문/자막 영상 오버레이 | 후처리 |
| AI-011 | `POST /api/v1/ai/overlay/subtitle-file` | 업로드 기반 질문/자막 영상 오버레이 | 후처리 |

---

## 4. 운영 권장 비동기 Job Mode

운영 환경에서는 앱서버가 영상을 GCS에 저장하고, AI 서버에는 signed URL인 `mediaUrl`과 인터뷰 컨텍스트만 전달한다. AI 서버는 Redis queue에 작업을 넣고 즉시 `202 Accepted`를 반환한다.

역할 분리:

- 웹/앱서버: 원본 비디오 Storage 적재, signed URL 발급, AI job 생성, polling 상태 표시, callback 수신, DB 저장
- AI 서버: `mediaUrl` 다운로드, AI-002 STT, AI-003~AI-009 후속 처리, AI-011 가공 영상 생성/업로드, AI-010 fallback, 최종 JSON callback 전송
- Redis: job queue와 polling snapshot 저장

파일 multipart 업로드 endpoint는 Postman/로컬 검증용으로 유지한다. 운영에서는 원본 파일을 AI 서버에 직접 업로드하지 않는다.

Request:

```text
POST /api/v1/ai/jobs
```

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
  "mediaUrl": "https://storage.googleapis.com/damso-videos/answers/ans_001.mov?X-Goog-Algorithm=...",
  "editedVideoUploadUrl": "https://storage.googleapis.com/damso-videos/answers/ans_001_edited.mp4?X-Goog-Algorithm=...",
  "mediaDurationSeconds": 39.9,
  "includeDownstream": true,
  "providerMode": "auto",
  "segmentationMode": "namo-turn",
  "callbackUrl": "https://app.example.com/internal/ai/jobs/ai_job_001/complete",
  "callbackToken": "server-issued-callback-token"
}
```

즉시 응답:

```json
{
  "jobId": "ai_job_001",
  "answerId": "ans_001",
  "questionId": "q_001",
  "status": "queued",
  "progress": 0,
  "currentStepLabel": "AI 작업 대기 중",
  "queuePosition": 1,
  "pollUrl": "/api/v1/ai/jobs/ai_job_001",
  "timingPollUrl": "/api/v1/ai/jobs/ai_job_001?includeResult=false",
  "callbackRegistered": true,
  "resultDelivery": "callback+polling-fallback",
  "mediaSourceType": "mediaUrl",
  "editedVideoRequested": true,
  "editedVideoUploadUrlRegistered": true,
  "segmentationMode": "namo-turn",
  "mediaDurationSeconds": 39.9,
  "elapsedSeconds": 0,
  "processingElapsedSeconds": 0,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 33.97,
  "result": null
}
```

Polling:

```text
GET /api/v1/ai/jobs/{job_id}?includeResult=false
```

Polling 응답은 진행률과 소요시간 확인용이다.

```json
{
  "jobId": "ai_job_001",
  "status": "processing",
  "progress": 35,
  "currentStepLabel": "AI-002 STT 처리 중",
  "elapsedSeconds": 12.4,
  "processingElapsedSeconds": 8.9,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 21.57,
  "hasResult": false,
  "resultOmitted": true,
  "resultDelivery": "callback"
}
```

Callback:

```text
POST {callbackUrl}
Authorization: Bearer {callbackToken}
Content-Type: application/json
```

완료 callback payload는 `status=completed`이며 `result.pipelineResults`에 AI-003~AI-009 결과를 포함한다. 실패 callback payload는 `status=failed`이며 `result.pipelineResults.AI-010`에 fallback 결과를 포함한다. callback 장애 시 웹서버는 `GET /api/v1/ai/jobs/{job_id}` 또는 `includeResult=true`로 최종 결과를 polling fallback 받을 수 있다.

### 4.1 웹서버 연동 상세 계약

이 섹션은 웹서버가 AI 서버를 호출하는 실제 운영 계약이다. 운영에서는 원본 비디오 파일을 AI 서버로 multipart 업로드하지 않고, 웹서버가 GCS에 적재한 뒤 접근 가능한 signed download URL만 `mediaUrl`로 전달한다.

전체 흐름:

```text
1. 웹서버가 원본 비디오를 GCS에 업로드한다.
2. 웹서버가 AI 서버 `POST /api/v1/ai/jobs`로 `mediaUrl`과 callback 정보를 전달한다.
3. AI 서버는 Redis queue에 job을 적재하고 즉시 `202 Accepted`를 반환한다.
4. 웹서버는 `GET /api/v1/ai/jobs/{jobId}?includeResult=false`로 진행률과 소요시간만 polling한다.
5. AI worker가 STT, AI-003~AI-009, 선택적 AI-011 가공 영상 업로드를 완료하면 `callbackUrl`로 최종 JSON을 POST한다.
6. callback 실패 또는 웹서버 장애 시 웹서버는 `GET /api/v1/ai/jobs/{jobId}?includeResult=true`로 결과를 fallback 조회한다.
```

#### 4.1.1 Job 생성, 웹서버 -> AI 서버

Endpoint:

```text
POST /api/v1/ai/jobs
```

Headers:

```text
Content-Type: application/json
X-Damso-AI-Key: <AI_SERVER_API_KEY>
```

Request body:

```json
{
  "jobId": "ai_job_ans_001",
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
  "segmentationMode": "namo-turn",
  "callbackUrl": "https://app.example.com/internal/ai/jobs/ai_job_ans_001/callback",
  "callbackToken": "server-issued-callback-token"
}
```

Request field:

| Field | Type | Required | Description |
|---|---|---:|---|
| `jobId` | string | N | 웹서버가 만든 idempotency key. 없으면 AI 서버가 생성한다. 운영에서는 웹서버 생성 권장 |
| `answerId` | string | Y | 앱 DB `answers.id` 또는 그에 대응되는 외부 식별자 |
| `questionId` | string | Y | 질문 식별자 |
| `send_user` | string | Y | 질문 발송자 이름 |
| `send_role` | string | Y | 질문 발송자 역할 |
| `question` | string | Y | 답변자가 받은 질문 원문 |
| `receive_user` | string | Y | 답변자 이름 |
| `receive_role` | string | Y | 답변자 역할 |
| `mediaUrl` | string | Y | GCS signed URL. AI 서버가 다운로드 가능한 URL |
| `editedVideoUploadUrl` | string | N | AI-011로 렌더링한 가공 mp4를 업로드할 GCS signed PUT URL. 값이 있으면 가공 영상 처리를 자동 실행 |
| `segmentationMode` | string | N | 기본 `namo-turn`. 자막/VAD segment 생성 방식 |
| `editedVideoUploadMethod` | string | N | 기본 `PUT`. GCS signed raw upload 방식 |
| `editedVideoContentType` | string | N | 기본 `video/mp4` |
| `processEditedVideo` | boolean | N | 명시적으로 가공 영상 처리 여부 지정. 없으면 `editedVideoUploadUrl` 존재 여부로 결정 |
| `requireEditedVideoUpload` | boolean | N | `true`이면 가공 영상 업로드 실패를 job 실패로 처리 |
| `mediaDurationSeconds` | number | N | 영상 길이. 있으면 예상 시간 계산에 즉시 사용 |
| `estimatedProcessingSeconds` | number | N | 웹서버가 직접 지정하는 예상 처리 시간. 있으면 이 값을 우선 사용 |
| `timeoutSeconds` | number | N | job 최대 처리 시간. 없으면 AI 서버 `DAMSO_AI_JOB_TIMEOUT_SEC` 사용 |
| `traceId` | string | N | 웹서버/AI서버 로그를 묶는 추적 ID. 없으면 `jobId` 사용 |
| `includeDownstream` | boolean | N | 기본 `true`. STT 후 AI-003~AI-009까지 함께 처리 |
| `providerMode` | string | N | 기본 `auto`. 자막 segment를 위해 local faster-whisper 우선 |
| `callbackUrl` | string | Y | 최종 결과를 받을 웹서버 endpoint |
| `callbackToken` | string | N | AI 서버가 callback 요청 시 `Authorization: Bearer`로 전달할 토큰 |

Response:

```text
202 Accepted
```

```json
{
  "jobId": "ai_job_ans_001",
  "answerId": "ans_001",
  "questionId": "q_001",
  "status": "queued",
  "traceId": "trace_ans_001",
  "progress": 0,
  "currentStepLabel": "AI 작업 대기 중",
  "queuePosition": 1,
  "pollUrl": "/api/v1/ai/jobs/ai_job_ans_001",
  "timingPollUrl": "/api/v1/ai/jobs/ai_job_ans_001?includeResult=false",
  "callbackRegistered": true,
  "resultDelivery": "callback+polling-fallback",
  "mediaSourceType": "mediaUrl",
  "editedVideoRequested": true,
  "editedVideoUploadUrlRegistered": true,
  "segmentationMode": "namo-turn",
  "mediaDurationSeconds": 39.9,
  "timeoutSeconds": 900,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 33.97,
  "elapsedSeconds": 0,
  "processingElapsedSeconds": 0,
  "result": null,
  "error": null
}
```

웹서버 처리 규칙:

- `202 Accepted`를 받으면 앱 DB의 AI job 상태를 `queued` 또는 `processing` 계열로 저장한다.
- 프론트에는 `timingPollUrl` 기반으로 진행률과 예상 시간을 표시한다.
- `result`는 이 응답에서 사용하지 않는다. 최종 결과는 callback이 1순위다.
- 같은 `jobId`로 중복 요청할 수 있으므로 웹서버는 `jobId`를 idempotency key로 관리한다.

#### 4.1.1-a 작업 취소, 웹서버 -> AI 서버

Endpoint:

```text
POST /api/v1/ai/jobs/{jobId}/cancel
```

Response:

```json
{
  "jobId": "ai_job_ans_001",
  "status": "canceled",
  "currentStepLabel": "AI 작업 취소 요청됨",
  "estimatedRemainingSeconds": 0,
  "hasResult": false,
  "resultOmitted": true
}
```

처리 규칙:

- `queued` 상태는 즉시 `canceled`가 된다.
- `processing` 상태는 STT/LLM/가공 영상 단계 사이의 checkpoint에서 취소된다.
- 이미 `completed`, `failed`, `canceled`인 job에는 idempotent하게 현재 상태를 반환한다.

#### 4.1.2 상태/시간 Polling, 웹서버 -> AI 서버

Endpoint:

```text
GET /api/v1/ai/jobs/{jobId}?includeResult=false
```

Headers:

```text
X-Damso-AI-Key: <AI_SERVER_API_KEY>
```

Response, queued:

```json
{
  "jobId": "ai_job_ans_001",
  "status": "queued",
  "progress": 0,
  "currentStepLabel": "AI 작업 대기 중",
  "queuePosition": 1,
  "elapsedSeconds": 3.12,
  "processingElapsedSeconds": 0,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 30.85,
  "hasResult": false,
  "resultOmitted": true,
  "resultDelivery": "callback"
}
```

Response, processing:

```json
{
  "jobId": "ai_job_ans_001",
  "status": "processing",
  "progress": 35,
  "currentStepLabel": "AI-002 STT 처리 중",
  "workerHeartbeatAt": "2026-07-06T11:09:20.156211Z",
  "queuePosition": 0,
  "elapsedSeconds": 12.4,
  "processingElapsedSeconds": 8.9,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 21.57,
  "hasResult": false,
  "resultOmitted": true,
  "resultDelivery": "callback"
}
```

Response, completed after callback:

```json
{
  "jobId": "ai_job_ans_001",
  "status": "completed",
  "progress": 100,
  "currentStepLabel": "AI 처리 완료",
  "elapsedSeconds": 5.74,
  "processingElapsedSeconds": 5.74,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 0,
  "hasResult": true,
  "resultOmitted": true,
  "resultDelivery": "callback",
  "callbackDelivery": {
    "delivered": true,
    "statusCode": 204,
    "attempts": 1,
    "deliveredAt": "2026-07-06T11:09:38.256211Z"
  }
}
```

웹서버 처리 규칙:

- Polling은 상태와 시간 표시용이다. `includeResult=false`를 기본으로 사용해 큰 JSON 전송을 피한다.
- 권장 polling 주기는 MVP 기준 2~5초다. 프론트 화면을 벗어나도 웹서버 job 상태 저장은 유지한다.
- `status=completed`이고 `callbackDelivery.delivered=true`이면 callback으로 받은 결과를 앱 DB에 저장한 상태여야 한다.
- `status=completed`인데 callback을 받지 못했거나 저장에 실패했다면 `includeResult=true`로 fallback 조회한다.
- `status=failed`이면 callback 또는 fallback polling의 `result.pipelineResults.AI-010`을 사용자 기본 결과로 사용한다.
- `workerHeartbeatAt`이 장시간 갱신되지 않으면 worker stuck으로 보고 운영 runbook 기준으로 worker를 재시작한다.

#### 4.1.3 최종 결과 Callback, AI 서버 -> 웹서버

웹서버가 job 생성 때 전달한 `callbackUrl`로 AI 서버가 최종 결과를 보낸다.

Endpoint:

```text
POST {callbackUrl}
```

Headers:

```text
Content-Type: application/json
Authorization: Bearer <callbackToken>
```

Callback payload, completed:

```json
{
  "jobId": "ai_job_ans_001",
  "answerId": "ans_001",
  "questionId": "q_001",
  "status": "completed",
  "progress": 100,
  "currentStepLabel": "AI 처리 완료",
  "elapsedSeconds": 5.74,
  "processingElapsedSeconds": 5.74,
  "estimatedTotalSeconds": 33.97,
  "estimatedRemainingSeconds": 0,
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  },
  "result": {
    "answerId": "ans_001",
    "questionId": "q_001",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "language": "ko",
    "transcript": "우리 아들 현수와 또 우리 딸 현지에게...",
    "segments": [
      {
        "startMs": 0,
        "endMs": 27200,
        "text": "우리 아들 현수와 또 우리 딸 현지에게..."
      }
    ],
    "confidence": 1.0,
    "warnings": [],
    "meta": {
      "provider": "faster_whisper",
      "model": "/workspace/source/models/faster-whisper-large-v3-turbo",
      "device": "cuda",
      "computeType": "float16",
      "usedFallback": false,
      "jobMode": "redis_queue"
    },
    "editedVideo": {
      "requested": true,
      "uploaded": true,
      "editedVideoUploadUrlRegistered": true,
      "editedVideoUploadMethod": "PUT",
      "editedVideoContentType": "video/mp4",
      "segmentationMode": "namo-turn",
      "transcriptSource": "AI-002 faster-whisper segments",
      "captionSegmentCount": 6,
      "sourceSegmentCount": 2,
      "upload": {
        "requested": true,
        "uploaded": true,
        "provider": "gcs-signed-url",
        "method": "PUT",
        "statusCode": 200,
        "sizeBytes": 4231120,
        "uploadedAt": "2026-07-06T11:09:38.256211Z"
      },
      "warnings": [],
      "meta": {
        "renderer": "ffmpeg_drawtext",
        "vadModel": "namo-turn",
        "processingSec": 7.42
      }
    },
    "pipelineResults": {
      "AI-003": {
        "diaryTitle": "가족에게 전한 고마움",
        "oneLineSummary": "자녀로 태어나 잘 자라준 것에 대한 고마움을 전한 답변입니다."
      },
      "AI-004": {
        "representativeQuote": "나의 아들딸로 태어나줘서 그게 가장 고마운 마음..."
      },
      "AI-005": {
        "emotionTags": ["고마움", "사랑", "따뜻함", "가족"]
      },
      "AI-006": {
        "followUpQuestions": ["그 마음을 처음 크게 느낀 순간은 언제였나요?"]
      },
      "AI-007": {
        "reviewRequired": false,
        "sensitivityFlags": []
      },
      "AI-008": {
        "status": "completed",
        "progress": 100
      },
      "AI-009": {
        "fourCutTitle": "공유할 영상 회고록",
        "shareRecommended": true
      },
      "AI-011": {
        "requested": true,
        "uploaded": true,
        "segmentationMode": "namo-turn"
      }
    }
  },
  "error": null
}
```

Callback payload, failed:

```json
{
  "jobId": "ai_job_ans_001",
  "answerId": "ans_001",
  "questionId": "q_001",
  "status": "failed",
  "progress": null,
  "currentStepLabel": "AI 처리 실패",
  "elapsedSeconds": 10.2,
  "estimatedRemainingSeconds": 0,
  "result": {
    "answerId": "ans_001",
    "questionId": "q_001",
    "transcript": "",
    "segments": [],
    "warnings": ["job_worker_failed"],
    "pipelineResults": {
      "AI-008": {
        "status": "failed",
        "progress": 0,
        "currentStepLabel": "AI 처리 실패"
      },
      "AI-010": {
        "fallbackTitle": "답변 처리 중 문제가 발생했어요",
        "fallbackSummary": "잠시 후 다시 시도하거나 기본 답변 화면을 보여주세요.",
        "reviewRequired": true
      }
    }
  },
  "error": "RuntimeError: mediaUrl download failed"
}
```

웹서버 callback 응답:

```text
204 No Content
```

또는

```text
200 OK
```

웹서버 처리 규칙:

- callback handler는 `jobId` 기준 idempotent하게 구현한다. 같은 callback이 재전송되어도 중복 저장하지 않는다.
- `Authorization: Bearer <callbackToken>`을 검증한다.
- 성공적으로 DB 저장까지 끝난 뒤 `2xx`를 반환한다.
- `2xx`가 아니거나 timeout이면 AI 서버는 설정된 횟수만큼 callback retry를 수행한다.
- callback retry를 모두 실패하면 Redis DLQ `damso:ai:callbacks:failed`에 실패 기록을 남긴다.
- `status=completed`이면 `result.transcript`, `result.segments`, `result.pipelineResults`를 `video_clips`와 관련 AI 결과 테이블에 저장한다.
- `result.editedVideo.uploaded=true`이면 웹서버는 자신이 발급한 `editedVideoUploadUrl`/object key와 `jobId` 매핑을 기준으로 가공 영상 URL을 DB에 저장한다.
- `result.editedVideo.uploaded=false`이고 원문 처리는 성공했다면 텍스트 결과는 저장하고, 가공 영상만 재처리하거나 사용자에게 원본 영상 fallback을 제공한다.
- `status=failed`이면 `result.pipelineResults.AI-010`을 저장하고 사용자에게 기본 안내 또는 재시도 UI를 제공한다.

#### 4.1.4 Callback 장애 시 결과 fallback 조회

Callback을 받지 못했거나 웹서버 저장 도중 실패했다면 결과 본문을 포함해서 polling한다.

Endpoint:

```text
GET /api/v1/ai/jobs/{jobId}?includeResult=true
```

Headers:

```text
X-Damso-AI-Key: <AI_SERVER_API_KEY>
```

Response:

```json
{
  "jobId": "ai_job_ans_001",
  "status": "completed",
  "progress": 100,
  "hasResult": true,
  "resultOmitted": false,
  "result": {
    "transcript": "우리 아들 현수와 또 우리 딸 현지에게...",
    "segments": [],
    "pipelineResults": {
      "AI-003": {},
      "AI-004": {},
      "AI-005": {},
      "AI-006": {},
      "AI-007": {},
      "AI-008": {},
      "AI-009": {}
    }
  }
}
```

웹서버 처리 규칙:

- 정상 운영의 1순위 결과 수신은 callback이다.
- `includeResult=true`는 callback 장애, 재처리 복구, 관리자 수동 복구용이다.
- 결과 JSON이 크므로 프론트에서 직접 자주 호출하지 않는다.

#### 4.1.5 가공 영상 처리, AI-011 자동 실행

`POST /api/v1/ai/jobs` 요청에 `editedVideoUploadUrl`이 있으면 AI worker는 AI-002 STT 결과를 기반으로 가공 영상 처리를 자동 실행한다.

처리 순서:

```text
AI-002 faster-whisper STT
-> STT `segments` 확보
-> Namo Turn Detector 기반 VAD/segment 보정
-> 질문 상단 overlay + 답변 자막 하단 overlay
-> ffmpeg mp4 렌더링
-> `editedVideoUploadUrl`로 GCS signed PUT 업로드
-> callback `result.editedVideo`, `result.pipelineResults.AI-011`에 결과 포함
```

업로드 계약:

| Field | Description |
|---|---|
| `editedVideoUploadUrl` | 웹서버가 발급한 GCS signed upload URL. 기본 raw `PUT` |
| `editedVideoUploadMethod` | 기본 `PUT`. `POST` raw body도 지원하지만 GCS policy-form POST는 비지원 |
| `editedVideoContentType` | 기본 `video/mp4` |
| `requireEditedVideoUpload` | `true`이면 업로드 실패 시 job을 failed로 처리 |

가공 영상 실패 처리:

- 텍스트/STT 처리는 성공했지만 가공 영상만 실패한 경우 기본값은 `status=completed`, `result.editedVideo.uploaded=false`다.
- 웹서버는 이 경우 텍스트 결과를 저장하고 가공 영상만 재처리할 수 있다.
- 반드시 가공 영상까지 성공해야 하는 플로우에서는 `requireEditedVideoUpload=true`를 보낸다.

권장 기술 스택:

| Layer | MVP | 운영 전환 |
|---|---|---|
| API | FastAPI | FastAPI |
| Queue | Redis-backed queue | Redis + RQ/Celery 또는 RabbitMQ |
| Worker | API 내장 background worker | 별도 worker process/container |
| Storage | signed URL download/upload | GCS + signed URL + lifecycle |
| Result delivery | callback-first + timing polling | callback retry + polling fallback + app DB 저장 |
| Security | API key/callback token | private network, mTLS/API key, short-lived signed URL |

역할 분리:

- 앱서버는 GCS 업로드, DB 저장, 사용자 권한, callback 수신, 프론트 상태 API를 담당한다.
- AI 서버는 media download, AI-002~AI-009 pipeline 실행, AI-011 가공 영상 업로드, fallback 생성, callback 전송을 담당한다.

Redis queue 환경 변수:

```bash
DAMSO_AI_QUEUE_BACKEND=redis
DAMSO_REDIS_URL=redis://damso-redis:6379/0
DAMSO_REDIS_PREFIX=damso:ai
DAMSO_AI_START_EMBEDDED_WORKER=false
DAMSO_AI_JOB_TIMEOUT_SEC=900
DAMSO_AI_ESTIMATE_BASE_SEC=20
DAMSO_AI_ESTIMATE_PER_MEDIA_SEC=0.35
DAMSO_AI_EDITED_VIDEO_ESTIMATE_BASE_SEC=15
DAMSO_AI_EDITED_VIDEO_ESTIMATE_PER_MEDIA_SEC=0.75
DAMSO_EDITED_VIDEO_UPLOAD_TIMEOUT_SEC=60
DAMSO_KEEP_EDITED_VIDEO_FILE=false
DAMSO_CALLBACK_TIMEOUT_SEC=10
DAMSO_CALLBACK_RETRY_COUNT=3
DAMSO_CALLBACK_RETRY_BACKOFF_SEC=1
DAMSO_ALLOW_FILE_MEDIA_URL=false
DAMSO_MEDIA_URL_ALLOWED_HOSTS=
DAMSO_MEDIA_ALLOWED_CONTENT_TYPES=video/mp4,video/quicktime,video/x-m4v,application/octet-stream
DAMSO_MEDIA_DOWNLOAD_MAX_BYTES=0
DAMSO_MEDIA_FILE_MAX_BYTES=0
DAMSO_MEDIA_MAX_DURATION_SEC=0
```

---

## 5. AI 처리 흐름

```text
Storage URL 또는 개발용 파일 입력
-> AI-002 STT
-> AI-003 다이어리 요약
-> AI-004 대표 명대사 추출
-> AI-005 감정 태그 생성
-> AI-006 후속 질문 추천
-> AI-007 민감정보/공유 검토
-> AI-008 처리 상태 산출
-> AI-009 인생네컷 메타데이터
-> editedVideoUploadUrl이 있으면 AI-011 가공 영상 생성/업로드
-> 운영은 callback, 개발 endpoint는 단일 API 응답 반환
```

실패 흐름:

```text
STT 실패 또는 후속 처리 실패
-> AI-008 failed 상태 생성
-> AI-010 fallback 결과 생성
-> pipelineResults에 AI-008, AI-010 반환
```

---

## 6. AI-002 JSON Path Mode, 개발/재처리용

Endpoint:

```text
POST /api/v1/ai/stt/transcribe
```

Request:

```json
{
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
  "providerMode": "auto",
  "includeDownstream": true,
  "jobId": "job_001",
  "familyLabel": "담소 가족",
  "shareTarget": "family"
}
```

---

## 7. AI-002 Multipart Upload Mode, 개발/테스트용

Endpoint:

```text
POST /api/v1/ai/stt/transcribe-file
```

Request form-data:

```text
file=@data/mock_data.mov
answerId=ans_001
questionId=q_001
send_user=최대현
send_role=둘째 아들
question=자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?
receive_user=최기섭
receive_role=아버지
language=ko
speakerHint=최기섭(아버지)
providerMode=auto
includeDownstream=true
jobId=job_001
familyLabel=담소 가족
shareTarget=family
```

---

## 8. AI-002 주요 옵션

| Field | Type | Default | Description |
|---|---|---|---|
| `providerMode` | string | `auto` | `auto`, `openrouter`, `faster-whisper`, `local`. `auto`는 자막용 timestamp segment 생성을 위해 local faster-whisper 먼저, OpenRouter STT fallback |
| `includeDownstream` | boolean | `true` | `true`면 AI-003~AI-009 결과를 `pipelineResults`에 함께 반환 |
| `jobId` | string | nullable | AI 처리 상태 추적용 ID |
| `familyLabel` | string | `담소 가족` | 인생네컷 공유 제목 생성에 사용 |
| `shareTarget` | string | `family` | 민감정보/공유 검토 기준 |
| `openrouterModel` | string | nullable | OpenRouter STT 모델 override. 기본 `microsoft/mai-transcribe-1.5` |
| `modelName` | string | nullable | faster-whisper/local 모델 override. 기본 `/workspace/source/models/faster-whisper-large-v3-turbo` |
| `device` | string | nullable | faster-whisper device override |
| `computeType` | string | nullable | faster-whisper compute type override |
| `beamSize` | integer | `5` | faster-whisper beam size |
| `vadFilter` | boolean | `true` | faster-whisper VAD 사용 여부 |

---

## 9. 메인 API 성공 응답 구조

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  },
  "language": "ko",
  "transcript": "하는 과정에서 초등학교 때든 중학교 때든...",
  "segments": [
    {
      "startMs": 0,
      "endMs": 20000,
      "text": "하는 과정에서 초등학교 때든 중학교 때든..."
    }
  ],
  "confidence": 0.92,
  "warnings": [],
  "meta": {
    "team": "담소",
    "app": "살아있는 회고록",
    "provider": "faster_whisper",
    "model": "/workspace/source/models/faster-whisper-large-v3-turbo",
    "device": "cuda",
    "computeType": "float16",
    "numWorkers": 8,
    "processingSec": 1.87,
    "usedFallback": false,
    "inputMode": "upload_file",
    "uploadedFilename": "mock_data.mov"
  },
  "pipelineResults": {
    "AI-003": {
      "diaryTitle": "아버지가 떠올린 가족 기억",
      "oneLineSummary": "아버지가 답변한 내용을 원문 기반으로 요약한 문장입니다.",
      "diaryBody": "질문과 답변 원문을 바탕으로 정리한 공유 전 초안입니다.",
      "sourceGrounded": true
    },
    "AI-004": {
      "representativeQuote": "하는 과정에서 초등학교 때든 중학교 때든...",
      "quoteCandidates": []
    },
    "AI-005": {
      "emotionTags": ["담담함", "기록"],
      "keywordCandidates": ["추억"]
    },
    "AI-006": {
      "followUpQuestions": [
        "그 이야기를 떠올리면 가장 선명한 장면은 무엇인가요?"
      ]
    },
    "AI-007": {
      "reviewRequired": false,
      "sensitivityFlags": []
    },
    "AI-008": {
      "jobId": "job_001",
      "status": "completed",
      "progress": 100,
      "currentStepLabel": "AI 처리 완료",
      "estimatedRemainingSeconds": 0,
      "canLeaveScreen": true
    },
    "AI-009": {
      "fourCutTitle": "공유할 영상 회고록",
      "shareTitle": "담소 가족의 영상 회고록",
      "shareDescription": "질문마다 한 컷씩 담긴 가족 기록입니다.",
      "clips": [
        {
          "slot": 1,
          "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제...",
          "quote": "하는 과정에서 초등학교 때든 중학교 때든...",
          "durationLabel": "00:20",
          "thumbnailTone": "natural"
        }
      ],
      "shareRecommended": true
    }
  }
}
```

---

## 10. 메인 API 실패 응답 구조

STT 실패 또는 후속 처리 실패 시 `pipelineResults`에 AI-008과 AI-010이 들어간다.

```json
{
  "transcript": "",
  "warnings": ["stt_failed"],
  "pipelineResults": {
    "AI-008": {
      "jobId": "job_001",
      "status": "failed",
      "progress": null,
      "currentStepLabel": "처리 실패",
      "estimatedRemainingSeconds": null,
      "canLeaveScreen": false,
      "retryable": true,
      "failedStep": "stt"
    },
    "AI-010": {
      "jobId": "job_001",
      "failedStep": "stt",
      "diaryTitle": "영상 답변이 저장되었어요.",
      "oneLineSummary": "AI 처리를 완료하지 못했습니다. 영상 저장 상태를 확인해 주세요.",
      "representativeQuote": "답변 영상에서 직접 확인해 주세요.",
      "emotionTags": ["기록"],
      "reviewRequired": true,
      "fallbackUsed": true,
      "retryable": true
    }
  }
}
```

---

## 11. AI-001 질문 추천 API

Endpoint:

```text
POST /api/v1/ai/questions/recommend
```

Request:

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "아버지가 자녀에게 꼭 들려주고 싶은 가족 기억은 무엇인가요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "conversation": "둘째 아들: 아버지 요즘은 어떤 시간이 제일 편하세요?",
  "existingQuestions": [
    "요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?"
  ],
  "providerMode": "auto"
}
```

Response:

```json
{
  "questions": [
    {"depth": "light", "text": "아버지의 요즘 하루 중 가장 편안한 순간은 언제인가요?"},
    {"depth": "medium", "text": "아버지의 어린 시절에서 아직도 선명한 장면은 무엇인가요?"},
    {"depth": "deep", "text": "아버지가 가족에게 오래 남기고 싶은 마음은 무엇인가요?"}
  ],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "아버지가 자녀에게 꼭 들려주고 싶은 가족 기억은 무엇인가요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

---

## 12. AI-011 질문/자막 영상 오버레이 API

Endpoint:

```text
POST /api/v1/ai/overlay/subtitle
POST /api/v1/ai/overlay/subtitle-file
```

Request:

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "mediaPath": "data/mock_data_v2.mp4",
  "outputPath": "tmp/AI-011-overlay-mock-data-v2.mp4",
  "transcript": "",
  "segments": [],
  "runSttIfMissing": true,
  "providerMode": "auto",
  "segmentationMode": "namo-turn",
  "uploadToStorage": true,
  "storageProvider": "gcs",
  "storageBucket": "",
  "storagePrefix": "damso-ai/overlays",
  "storagePublicBaseUrl": ""
}
```

`segments`가 있으면 해당 segment 기준으로 렌더링하고, 비어 있으면 `runSttIfMissing=true` 기준으로 AI-002 STT를 먼저 실행한다.

Response:

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "inputMediaPath": "/workspace/data/mock_data_v2.mp4",
  "outputMediaPath": "/workspace/tmp/AI-011-overlay-mock-data-v2.mp4",
  "outputMediaUrl": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
  "storageKey": "damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
  "storage": {
    "uploadRequested": true,
    "uploaded": true,
    "provider": "gcs",
    "bucket": "bucket",
    "objectName": "damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
    "storageUri": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
    "mediaUrl": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4"
  },
  "transcript": "우리 아들 현수와 또 우리 딸 현지에게...",
  "sourceSegments": [
    {"startMs": 0, "endMs": 27200, "text": "우리 아들 현수와 또 우리 딸 현지에게..."}
  ],
  "captionSegments": [
    {"startMs": 0, "endMs": 3600, "text": "우리 아들 현수와 또"}
  ],
  "style": {
    "questionFont": "/workspace/source/assets/fonts/BMJUA/BMJUA_ttf.ttf",
    "subtitleFont": "/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf",
    "questionColor": "#F9F5E5",
    "subtitleColor": "#E4CD34",
    "questionPosition": "top_center_always_on",
    "subtitlePosition": "bottom_center_timed"
  },
  "warnings": [],
  "meta": {
    "renderer": "ffmpeg_drawtext",
    "sttProvider": "faster_whisper",
    "captionSegmentCount": 8
  }
}
```

규칙:

- 질문은 영상 전체 구간 동안 상단 중앙에 계속 overlay한다.
- 자막은 `captionSegments`의 `startMs`, `endMs` 기준으로 하단 중앙에 표시한다.
- 긴 whisper segment는 읽기 가능한 caption segment로 나누고 원 segment 시간 안에서 비례 배분한다.
- OpenRouter STT는 세밀한 자막 segment가 부족하므로 기본값은 local faster-whisper 기반 `providerMode=auto`다.
- 질문에는 검정 반투명 배경을 적용하고, 자막에는 배경을 적용하지 않는다.
- `segmentationMode` 기본값은 `namo-turn`이며, `none`, `pyannote`, `namo-turn`을 지원한다.
- `pyannote`는 `pyannote/segmentation-3.0` 모델 조건 동의와 HF token이 필요하며, 실패 시 기본 segmentation으로 fallback한다.
- `namo-turn`은 `videosdk-live/Namo-Turn-Detector-v1-Multilingual` ONNX 모델로 텍스트 turn boundary를 판단한다.
- `namo-turn` mode에서 `segments`가 비어 있으면 whisper STT와 Namo 모델 prewarm을 병렬로 시작한다. Namo 최종 판단은 transcript가 나온 뒤 수행한다.
- `uploadToStorage=true`이면 렌더링된 mp4를 GCS로 업로드하고 `outputMediaUrl`, `storageKey`, `storage`를 반환한다.
- GCS 설정은 `DAMSO_GCS_BUCKET`, `DAMSO_GCS_PREFIX`, `DAMSO_GCS_PUBLIC_BASE_URL`, `GOOGLE_APPLICATION_CREDENTIALS` 또는 요청 필드로 나중에 채운다.

---

## 13. 개별 재처리 API 입력 요약

개별 API는 메인 AI-002 pipeline 실패 후 부분 재처리하거나, 특정 산출물만 갱신할 때 사용한다.

| ID | Endpoint | Required Inputs |
|---|---|---|
| AI-003 | `POST /api/v1/ai/summary/generate` | 공통 컨텍스트, `transcript`, `recordedAt` |
| AI-004 | `POST /api/v1/ai/quotes/extract` | 공통 컨텍스트, `transcript` |
| AI-005 | `POST /api/v1/ai/keywords/emotion-tags` | 공통 컨텍스트, `transcript` |
| AI-006 | `POST /api/v1/ai/questions/follow-up` | 공통 컨텍스트, `transcript`, `sensitivityFlags` |
| AI-007 | `POST /api/v1/ai/safety/review` | 공통 컨텍스트, `transcript`, `shareTarget` |
| AI-008 | `POST /api/v1/ai/status/calculate` | 공통 컨텍스트, `jobId`, `completedSteps`, `reviewRequired` |
| AI-009 | `POST /api/v1/ai/fourcut/metadata` | 공통 컨텍스트, `familyLabel`, `entries`, `safety` |
| AI-010 | `POST /api/v1/ai/fallback/result` | 공통 컨텍스트, `jobId`, `failedStep`, `hasTranscript` |
| AI-011 | `POST /api/v1/ai/overlay/subtitle` | 공통 컨텍스트, `answerId`, `questionId`, `mediaPath`, `outputPath`, `segments` |

---

## 14. 검증 기준

- `POST /api/v1/ai/jobs`는 `202 Accepted`와 `queued` 상태를 즉시 반환해야 한다.
- `GET /api/v1/ai/jobs/{job_id}`는 `queued`, `processing`, `completed`, `failed` 중 하나를 반환해야 한다.
- job 완료 시 `result.pipelineResults.AI-003`~`result.pipelineResults.AI-009`가 포함되어야 한다.
- `includeDownstream=true`일 때 AI-002 응답에 `pipelineResults.AI-003`~`pipelineResults.AI-009`가 포함되어야 한다.
- `includeDownstream=false`일 때는 기존 STT 응답만 반환되어야 한다.
- STT 실패 시 `pipelineResults.AI-008.status`는 `failed`여야 한다.
- STT 실패 시 `pipelineResults.AI-010.fallbackUsed`는 `true`여야 한다.
- 모든 주요 결과는 `interviewContext`를 포함해야 한다.
- `transcript`가 비어 있지 않으면 AI-003~AI-009는 transcript 기반으로 생성되어야 한다.
