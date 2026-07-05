# AI-002 답변 영상 STT

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/stt/transcribe`, `POST /api/v1/ai/stt/transcribe-file` |
| Source | `source/stt` |
| Skill | `skills/stt` |
| Primary Provider | local faster-whisper `/workspace/source/models/faster-whisper-large-v3-turbo` |
| Fallback Provider | OpenRouter STT `microsoft/mai-transcribe-1.5` |

## 목적

답변 영상 또는 음성 파일에서 한국어 발화를 transcript와 segment로 변환한다.

## 입력

JSON path mode:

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

Multipart upload mode:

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
  "pipelineResults": {
    "AI-003": {"diaryTitle": "아버지가 떠올린 가족 기억"},
    "AI-004": {"representativeQuote": "하는 과정에서 초등학교 때든 중학교 때든..."},
    "AI-005": {"emotionTags": ["담담함", "기록"]},
    "AI-006": {"followUpQuestions": ["그 이야기를 떠올리면 가장 선명한 장면은 무엇인가요?"]},
    "AI-007": {"reviewRequired": false, "sensitivityFlags": []},
    "AI-008": {"status": "completed", "progress": 100},
    "AI-009": {"fourCutTitle": "공유할 영상 회고록", "shareRecommended": true}
  }
}
```

## 처리 방식

1. 입력 파일 경로 또는 업로드 파일을 확인한다.
2. `providerMode=auto`이면 local faster-whisper를 먼저 호출한다.
3. faster-whisper segment의 `startMs`, `endMs`를 자막 오버레이의 기본 시간축으로 사용한다.
4. local faster-whisper 실패 또는 빈 transcript 반환 시 OpenRouter STT로 fallback한다.
5. transcript, segment, confidence, warnings를 표준 구조로 반환한다.
6. `includeDownstream=true`이면 AI-003~AI-009를 순차 실행해 `pipelineResults`에 함께 반환한다.
7. STT 또는 후속 처리 실패 시 AI-008 실패 상태와 AI-010 fallback 결과를 반환한다.

## 규칙

- 기본 언어는 한국어다.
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
