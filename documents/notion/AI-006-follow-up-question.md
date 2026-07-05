# AI-006 후속 질문 추천

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P1 |
| Endpoint | `POST /api/v1/ai/questions/follow-up` |
| Source | `source/summary/followup.py` |
| Skill | `skills/summary` |

## 목적

답변 이후 자연스럽게 이어질 다음 질문을 추천한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "젊은 시절 가장 기억에 남는 꿈은 무엇이었나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "선생님이 되고 싶었는데 집안 형편 때문에 포기했어.",
  "sensitivityFlags": []
}
```

## 출력

```json
{
  "followUpQuestions": [
    "그 꿈을 처음 품게 된 계기는 무엇이었나요?",
    "지금 돌아보면 그 시절의 나에게 어떤 말을 해주고 싶으세요?"
  ],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "젊은 시절 가장 기억에 남는 꿈은 무엇이었나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 처리 방식

1. question과 transcript를 함께 분석한다.
2. 민감 플래그가 있으면 부드럽고 선택 가능한 질문을 우선한다.
3. 꿈, 가족 시간, 건강, 고마움 등 주요 주제별 후속 질문 후보를 선택한다.
4. 중복을 제거하고 최대 3개만 반환한다.

## 규칙

- 이미 답한 내용을 반복하지 않는다.
- 답변자를 몰아붙이는 상담식 질문을 피한다.
- 민감한 답변 이후에는 공유 범위나 기록 의사를 먼저 확인하는 질문을 사용한다.
- 후속 질문은 1~3개로 제한한다.

## 검증 기준

- 기존 답변과 자연스럽게 이어지는지 확인한다.
- 질문이 과도하게 사적이거나 공격적이지 않은지 확인한다.
- 다음 촬영으로 이어질 만큼 명확한지 확인한다.

