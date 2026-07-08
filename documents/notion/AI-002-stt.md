# AI-002 답변 영상 STT

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | 운영: `POST /api/v1/ai/jobs`, 개발/재처리: `POST /api/v1/ai/stt/transcribe`, `POST /api/v1/ai/stt/transcribe-file` |
| Source | `source/stt` |
| Skill | `skills/stt` |
| Primary Provider | local faster-whisper `/workspace/source/models/faster-whisper-large-v3-turbo` |
| Fallback Provider | OpenRouter STT `microsoft/mai-transcribe-1.5` |

## 목적

답변 영상 또는 음성 파일에서 한국어 발화를 transcript와 segment로 변환한다. 운영에서는 앱서버가 원본 영상을 GCS에 먼저 저장하고, AI 서버에는 GCS signed download `mediaUrl`만 전달한다. multipart 파일 업로드는 Postman/로컬 검증용이다.

## 입력

Production async job mode:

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
  "segmentationMode": "namo-turn",
  "callbackUrl": "https://app.example.com/internal/ai/jobs/ai_job_001/callback",
  "callbackToken": "server-issued-callback-token"
}
```

웹서버 운영 호출 규칙:

- 웹서버는 원본 비디오를 GCS에 저장한 뒤 signed URL을 `mediaUrl`로 전달한다.
- AI 서버는 `POST /api/v1/ai/jobs` 요청을 Redis queue에 적재하고 `202 Accepted`를 즉시 반환한다.
- 웹서버는 `timingPollUrl` 또는 `GET /api/v1/ai/jobs/{jobId}?includeResult=false`로 진행률, 소요시간, 예상 남은 시간만 polling한다.
- AI worker가 STT와 AI-003~AI-009 처리를 완료하면 `callbackUrl`로 최종 JSON을 POST한다.
- `editedVideoUploadUrl`이 있으면 AI worker가 STT segment 기반으로 질문/자막 overlay 영상을 생성하고 해당 GCS signed PUT URL로 업로드한다.
- callback 장애 시 웹서버는 `GET /api/v1/ai/jobs/{jobId}?includeResult=true`로 결과를 fallback 조회한다.
- callback retry를 모두 실패하면 Redis DLQ `damso:ai:callbacks:failed`에 실패 기록을 남긴다.
- 작업 취소는 `POST /api/v1/ai/jobs/{jobId}/cancel`로 요청한다.

JSON path mode, 개발/재처리용:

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
  "includeDownstream": true
}
```

Multipart upload mode, 개발/테스트용:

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
```

## 출력

운영 생성 응답:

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

운영 polling 응답:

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
  "resultOmitted": true
}
```

운영 callback 또는 개발 endpoint 응답:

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
    {"startMs": 0, "endMs": 20000, "text": "하는 과정에서 초등학교 때든 중학교 때든..."}
  ],
  "confidence": 0.92,
  "warnings": [],
  "meta": {
    "provider": "faster_whisper",
    "model": "/workspace/source/models/faster-whisper-large-v3-turbo",
    "device": "cuda",
    "computeType": "float16",
    "usedFallback": false
  },
  "editedVideo": {
    "requested": true,
    "uploaded": true,
    "editedVideoUploadUrlRegistered": true,
    "editedVideoUploadMethod": "PUT",
    "segmentationMode": "namo-turn",
    "captionSegmentCount": 6,
    "upload": {
      "requested": true,
      "uploaded": true,
      "provider": "gcs-signed-url",
      "method": "PUT",
      "statusCode": 200
    }
  },
  "pipelineResults": {
    "AI-003": {"diaryTitle": "아버지가 떠올린 가족 기억"},
    "AI-004": {"representativeQuote": "하는 과정에서 초등학교 때든 중학교 때든..."},
    "AI-005": {"emotionTags": ["담담함", "기록"]},
    "AI-006": {"followUpQuestions": ["그 이야기를 떠올리면 가장 선명한 장면은 무엇인가요?"]},
    "AI-007": {"reviewRequired": false, "sensitivityFlags": []},
    "AI-008": {"status": "completed", "progress": 100},
    "AI-009": {"fourCutTitle": "공유할 영상 회고록", "shareRecommended": true},
    "AI-011": {"requested": true, "uploaded": true, "segmentationMode": "namo-turn"}
  }
}
```

운영 callback HTTP 계약:

```text
POST {callbackUrl}
Content-Type: application/json
Authorization: Bearer {callbackToken}
```

웹서버는 callback payload를 DB에 저장한 뒤 `200 OK` 또는 `204 No Content`를 반환한다. `2xx`가 아니거나 timeout이면 AI 서버는 callback retry를 수행하며, 웹서버는 `jobId` 기준으로 callback 저장을 idempotent하게 처리해야 한다.

## 처리 방식

1. 운영 job은 `mediaUrl`을 임시 파일로 다운로드한다.
2. 개발/재처리 endpoint는 입력 파일 경로 또는 업로드 파일을 확인한다.
3. `providerMode=auto`이면 local faster-whisper를 먼저 호출한다.
4. faster-whisper segment의 `startMs`, `endMs`를 자막 오버레이의 기본 시간축으로 사용한다.
5. local faster-whisper 실패 또는 빈 transcript 반환 시 OpenRouter STT로 fallback한다.
6. transcript, segment, confidence, warnings를 표준 구조로 반환한다.
7. `includeDownstream=true`이면 AI-003~AI-009를 순차 실행해 `pipelineResults`에 함께 반환한다.
8. `editedVideoUploadUrl`이 있으면 STT segment 기반으로 AI-011 가공 영상을 렌더링하고 GCS signed PUT URL로 업로드한다.
9. 운영 job은 완료/실패 snapshot을 `callbackUrl`로 POST하고, polling에는 소요시간/상태를 제공한다.
10. STT 또는 후속 처리 실패 시 AI-008 실패 상태와 AI-010 fallback 결과를 반환한다.

## 규칙

- 기본 언어는 한국어다.
- 운영에서는 원본 파일 multipart 업로드 대신 GCS signed `mediaUrl`을 사용한다.
- 운영에서 가공 영상이 필요하면 GCS signed PUT `editedVideoUploadUrl`을 함께 보낸다. 기본 업로드 방식은 raw `PUT video/mp4`다.
- 운영에서는 `DAMSO_ALLOW_FILE_MEDIA_URL=false`, `DAMSO_MEDIA_URL_ALLOWED_HOSTS`, `DAMSO_MEDIA_ALLOWED_CONTENT_TYPES`, 크기/길이 제한을 적용한다.
- 자막 오버레이가 필요한 응답은 `providerMode=auto` 또는 `providerMode=faster-whisper`를 사용한다.
- OpenRouter STT는 전체 transcript 확인에는 사용할 수 있으나 현재 연동에서는 세밀한 자막 segment를 기대하지 않는다.
- 발화가 불명확하면 무리하게 추측하지 않는다.
- 전체 transcript를 운영 로그에 무분별하게 남기지 않는다.
- STT 결과는 AI-003~AI-007의 사실 근거로 사용한다.

## 검증 기준

- transcript가 비어 있지 않은지 확인한다.
- `interviewContext`가 후속 API로 그대로 전달 가능한지 확인한다.
- local faster-whisper 실패 시 OpenRouter fallback 경로가 동작하는지 확인한다.
- upload endpoint와 path endpoint가 같은 응답 구조를 반환하는지 확인한다.
- job endpoint가 `mediaUrl` 입력을 받아 `202 Accepted`, timing polling, callback result 구조를 반환하는지 확인한다.
