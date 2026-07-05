# AI-010 실패 시 fallback

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/fallback/result` |
| Source | `source/fallback` |
| Skill | `skills/fallback` |

## 목적

외부 모델 호출 실패, STT 실패, JSON 파싱 실패 등 부분 실패 상황에서도 사용자 흐름이 끊기지 않도록 최소 결과를 반환한다.

## 입력

```json
{
  "jobId": "job_001",
  "failedStep": "llm_processing",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "나에게 남기고 싶은 말이 있어?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "hasTranscript": true
}
```

## 출력

```json
{
  "jobId": "job_001",
  "failedStep": "llm_processing",
  "diaryTitle": "영상 답변이 저장되었어요.",
  "oneLineSummary": "AI 정리를 완료하지 못했습니다. 저장된 답변 원문을 확인해 주세요.",
  "representativeQuote": "답변 영상에서 직접 확인해 주세요.",
  "emotionTags": ["기록"],
  "reviewRequired": true,
  "fallbackUsed": true,
  "retryable": true,
  "question": "나에게 남기고 싶은 말이 있어?",
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "나에게 남기고 싶은 말이 있어?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 처리 방식

1. 실패 단계와 transcript 존재 여부를 확인한다.
2. transcript가 있으면 원문 확인과 재시도 안내를 반환한다.
3. transcript가 없으면 요약과 명대사를 추측하지 않는다.
4. 공유 검토가 필요하도록 보수적으로 처리한다.

## 규칙

- fallback은 AI가 내용을 이해한 것처럼 꾸미지 않는다.
- transcript가 없으면 요약, 명대사, 감정 태그를 추측하지 않는다.
- 사용자가 재처리할 수 있도록 `retryable=true`를 반환한다.
- 공유 전 검토가 필요하도록 `reviewRequired=true`를 기본으로 둔다.

## 검증 기준

- 실패 단계별 최소 결과가 반환되는지 확인한다.
- `fallbackUsed=true`가 명확히 표시되는지 확인한다.
- `interviewContext`가 누락되지 않는지 확인한다.

