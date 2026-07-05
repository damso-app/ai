# AI-006 후속 질문 추천

## 목적

답변 내용을 바탕으로 다음 대화를 자연스럽게 이어갈 질문을 제안한다.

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
    "그 꿈을 품게 된 계기는 무엇이었나요?",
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

## 규칙

- 이미 답한 내용을 반복하지 않는다.
- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 답변자를 몰아붙이는 상담식 질문을 피한다.
- 민감한 내용이 감지되면 부드럽고 선택 가능한 방식으로 묻는다.
- 후속 질문은 1~3개로 제한한다.

## 검증 기준

- 기존 답변과 자연스럽게 이어지는가?
- 질문이 과도하게 사적이거나 공격적이지 않은가?
- 다음 촬영으로 이어질 만큼 명확한가?
