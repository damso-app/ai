# 살아있는 회고록 AI API 기능명세서

## 1. 문서 목적

`살아있는 회고록` AI API의 현재 동작 기준 기능명세서다.

핵심 변경점:

- 모든 AI API endpoint는 인프라 라우팅 규칙에 따라 `/api/v1/ai/{기능}` 형태를 사용한다.
- 운영 권장 방식은 앱서버가 Object Storage에 원본 영상을 저장한 뒤 `POST /api/v1/ai/jobs`로 `mediaUrl`만 전달하는 구조다.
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

운영 환경에서는 앱서버가 영상을 Object Storage에 저장하고, AI 서버에는 signed URL인 `mediaUrl`과 인터뷰 컨텍스트만 전달한다. AI 서버는 Redis queue에 작업을 넣고 즉시 `202 Accepted`를 반환한다.

역할 분리:

- 웹/앱서버: 원본 비디오 Storage 적재, signed URL 발급, AI job 생성, polling 상태 표시, callback 수신, DB 저장
- AI 서버: `mediaUrl` 다운로드, AI-002 STT, AI-003~AI-009 후속 처리, AI-010 fallback, 최종 JSON callback 전송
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
  "mediaUrl": "https://object-storage.example.com/signed/answers/ans_001.mov",
  "mediaDurationSeconds": 39.9,
  "includeDownstream": true,
  "providerMode": "auto",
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

권장 기술 스택:

| Layer | MVP | 운영 전환 |
|---|---|---|
| API | FastAPI | FastAPI |
| Queue | Redis-backed queue | Redis + RQ/Celery 또는 RabbitMQ |
| Worker | API 내장 background worker | 별도 worker process/container |
| Storage | signed URL download | S3 호환 Object Storage + signed URL + lifecycle |
| Result delivery | callback-first + timing polling | callback retry + polling fallback + app DB 저장 |
| Security | API key/callback token | private network, mTLS/API key, short-lived signed URL |

역할 분리:

- 앱서버는 Object Storage 업로드, DB 저장, 사용자 권한, callback 수신, 프론트 상태 API를 담당한다.
- AI 서버는 media download, AI-002~AI-009 pipeline 실행, fallback 생성, callback 전송을 담당한다.

Redis queue 환경 변수:

```bash
DAMSO_AI_QUEUE_BACKEND=redis
DAMSO_REDIS_URL=redis://damso-redis:6379/0
DAMSO_REDIS_PREFIX=damso:ai
DAMSO_AI_ESTIMATE_BASE_SEC=20
DAMSO_AI_ESTIMATE_PER_MEDIA_SEC=0.35
DAMSO_CALLBACK_TIMEOUT_SEC=10
DAMSO_CALLBACK_RETRY_COUNT=3
DAMSO_CALLBACK_RETRY_BACKOFF_SEC=1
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
- `uploadToStorage=true`이면 렌더링된 mp4를 Object Storage로 업로드하고 `outputMediaUrl`, `storageKey`, `storage`를 반환한다.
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
