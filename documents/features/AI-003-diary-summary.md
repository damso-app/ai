# AI-003 다이어리 요약 생성

## 목적

질문과 transcript를 바탕으로 가족 다이어리에서 읽기 쉬운 제목, 한 줄 요약, 본문 요약을 생성한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "나에게 남기고 싶은 말이 있어?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
  "recordedAt": "2026-07-05T09:41:00+09:00"
}
```

## 출력

```json
{
  "diaryTitle": "자녀에게 건네는 응원의 말",
  "oneLineSummary": "아버지가 자녀에게 건강과 선택에 대한 응원을 전한 답변입니다.",
  "diaryBody": "이 답변에는 자녀가 자신의 길을 편안히 걸어가길 바라는 마음이 담겨 있습니다.",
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

## 규칙

- transcript에 없는 사건, 감정, 사실을 만들지 않는다.
- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 문체는 따뜻하되 과장하거나 지나치게 무겁게 쓰지 않는다.
- 발화 주체를 명확히 한다.
- 공유 전 사용자가 확인할 수 있는 초안으로 생성한다.

## 검증 기준

- 요약이 질문과 transcript에 근거하는가?
- 한 줄 요약이 모바일 카드에 들어갈 만큼 짧은가?
- 추측성 표현이 들어가지 않았는가?
- `sourceGrounded`가 false가 되는 상황이 명확한가?
