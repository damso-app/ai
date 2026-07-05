# AI-001 인터뷰 질문 추천

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/questions/recommend` |
| Source | `source/question` |
| Skill | `skills/question` |
| Primary Model | Local EXAONE 3.5 7.8B |
| Fallback Model | OpenRouter cloud LLM |

## 목적

질문을 보내는 가족 구성원과 받는 가족 구성원의 관계, 기존 대화 내용, 기존 질문을 바탕으로 인터뷰 질문 후보를 추천한다.

## 입력

공통 컨텍스트에 `conversation`, `existingQuestions`를 추가한다.

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "아버지가 자녀에게 꼭 들려주고 싶은 가족 기억은 무엇인가요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "conversation": "둘째 아들: 아버지 요즘은 어떤 시간이 제일 편하세요? 아버지: 저녁 먹고 조용히 앉아 있을 때가 좋지.",
  "existingQuestions": [
    "요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?"
  ],
  "providerMode": "auto"
}
```

## 출력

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
  },
  "meta": {
    "team": "담소",
    "app": "살아있는 회고록",
    "usedFallback": false
  }
}
```

## 처리 방식

1. 공통 컨텍스트와 대화 내용을 prompt로 변환한다.
2. local LLM을 1순위로 호출한다.
3. local 실패 시 OpenRouter cloud LLM으로 fallback한다.
4. JSON schema 또는 output parser로 `questions` 구조를 검증한다.
5. 부족한 depth는 규칙 기반 fallback 질문으로 보강한다.

## 규칙

- `light`, `medium`, `deep` 각각 3개씩 총 9개 질문을 반환한다.
- 질문은 한 문장으로 작성한다.
- 기존 질문과 의미가 겹치면 제외한다.
- 고령 사용자도 이해하기 쉬운 한국어를 사용한다.
- 죽음, 후회, 상실 같은 무거운 질문은 `deep`에만 배치한다.

## 검증 기준

- 질문이 총 9개인지 확인한다.
- depth별 질문 수가 3개인지 확인한다.
- `receive_role`이 질문 표현에 자연스럽게 반영되는지 확인한다.
- JSON parse 실패 시 fallback 결과가 반환되는지 확인한다.

