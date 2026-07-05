# AI-004 대표 명대사 추출

## 목적

답변에서 가족이 다시 보고 싶은 핵심 문장을 대표 명대사와 후보 문장으로 추출한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "나에게 남기고 싶은 말이 있어?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어. 그게 제일 바라는 거야."
}
```

## 출력

```json
{
  "representativeQuote": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
  "quoteCandidates": [
    {
      "text": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
      "reason": "자녀에게 남기는 응원의 핵심 문장"
    }
  ],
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

- 실제 발화에 가까운 문장을 우선 선택한다.
- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 문장을 다듬더라도 의미를 바꾸지 않는다.
- 대표 명대사는 1~2문장으로 제한한다.
- transcript에 없는 문장을 새로 창작하지 않는다.

## 검증 기준

- 대표 명대사가 transcript에서 근거를 찾을 수 있는가?
- 길이가 카드 UI에 들어갈 만큼 짧은가?
- 감성적으로 과장된 문장으로 바뀌지 않았는가?
