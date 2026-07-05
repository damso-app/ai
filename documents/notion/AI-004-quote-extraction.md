# AI-004 대표 명대사 추출

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/quotes/extract` |
| Source | `source/summary/quotes.py` |
| Skill | `skills/summary` |

## 목적

답변 transcript에서 가족이 다시 보고 싶은 핵심 문장을 대표 명대사와 후보 문장으로 추출한다.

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
      "reason": "가족에게 전하는 바람과 응원이 담긴 문장"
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

## 처리 방식

1. transcript를 문장 단위로 분리한다.
2. 길이, 감정 키워드, 문장 완결성을 기준으로 점수를 매긴다.
3. 상위 문장을 대표 명대사와 후보 문장으로 반환한다.
4. transcript가 비어 있으면 원문 확인 안내를 반환한다.

## 규칙

- transcript에 없는 문장을 새로 만들지 않는다.
- 문장을 다듬더라도 의미를 바꾸지 않는다.
- 대표 명대사는 1~2문장 이내로 제한한다.
- 모바일 카드에 들어갈 길이로 줄인다.

## 검증 기준

- 대표 명대사가 transcript에서 근거를 찾을 수 있는지 확인한다.
- 후보 문장마다 reason이 포함되는지 확인한다.
- 과장된 감성 문장으로 바뀌지 않는지 확인한다.

