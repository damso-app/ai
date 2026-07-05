# AI-003 다이어리 요약 생성

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/summary/generate` |
| Source | `source/summary/diary.py` |
| Skill | `skills/summary` |

## 목적

질문과 STT transcript를 바탕으로 가족 다이어리에서 읽기 쉬운 제목, 한 줄 요약, 본문 초안을 생성한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "나에게 남기고 싶은 말이 있어?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어. 그게 제일 바라는 거야.",
  "recordedAt": "2026-07-05T09:41:00+09:00"
}
```

## 출력

```json
{
  "diaryTitle": "아버지가 남긴 말",
  "oneLineSummary": "아버지가 자녀에게 건강과 선택에 대한 응원을 전한 답변입니다.",
  "diaryBody": "질문과 답변 원문을 바탕으로 정리한 공유 전 초안입니다.",
  "sourceGrounded": true,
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

1. transcript를 문장 단위로 정리한다.
2. 질문과 transcript 키워드에 따라 제목 후보를 만든다.
3. 첫 핵심 문장을 바탕으로 한 줄 요약을 만든다.
4. 원문 기반 다이어리 초안을 만든다.
5. transcript가 비어 있으면 `sourceGrounded=false`와 warning을 반환한다.

## 규칙

- transcript에 없는 사건, 감정, 사실을 만들지 않는다.
- 문체는 따뜻하되 과장하지 않는다.
- 답변 주체는 `receive_role` 기준으로 표현한다.
- 사용자가 공유 전에 확인할 수 있는 초안으로 작성한다.

## 검증 기준

- `sourceGrounded=true`일 때 요약이 transcript에 근거하는지 확인한다.
- transcript가 비어 있으면 fallback성 안내가 나오는지 확인한다.
- 한 줄 요약이 카드 UI에 들어갈 만큼 짧은지 확인한다.

