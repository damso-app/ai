# AI-001 인터뷰 질문 추천

## 목적

가족 구성원 한 명이 다른 가족 구성원에게 보낼 수 있는 인터뷰 질문 추천 리스트를 생성한다.

초기 구현은 사용자 데이터가 없으므로 mock 대화 내용을 입력으로 사용한다. 이후 실제 가족 대화 이력, 관계 정보, 주제 선호가 생기면 같은 입력 구조에 필드를 확장한다.

## 처리 방식

```text
Text(대화내용, 보내는 사람, 받는 사람)
-> Local LLM 우선 처리
-> 실패 시 OpenRouter cloud LLM fallback
-> JSON(추천 질문 리스트)
```

기본 운영 경로는 다음과 같다.

1. 1순위: local LLM `LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct`
2. 2순위 fallback: cloud LLM `nvidia/nemotron-3-ultra-550b-a55b:free` via OpenRouter

속도 우선 모드에서는 local LLM을 `EXAONE-3.5-2.4B-Instruct`로 바꿀 수 있다.

## 입력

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
  ]
}
```

## 출력

```json
{
  "questions": [
    {
      "depth": "light",
      "text": "요즘 하루 중 가장 마음이 편안한 순간은 언제예요?"
    },
    {
      "depth": "medium",
      "text": "아버지가 젊었을 때 꼭 이루고 싶었던 일은 무엇이었나요?"
    },
    {
      "depth": "deep",
      "text": "가족에게 오래 기억되었으면 하는 아버지의 마음은 무엇인가요?"
    }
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
    "provider": "local_hf",
    "model": "exaone-7.8b",
    "temperature": 0.7,
    "usedFallback": false
  }
}
```

## 규칙

- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 질문은 한 번에 하나의 생각만 묻는다.
- `light`, `medium`, `deep` 세 단계로 나눈다.
- 각 단계별 질문은 3개씩 생성한다.
- 죽음, 후회, 상실 같은 무거운 질문은 초기 추천에서 강하게 제시하지 않는다.
- 사용자가 그대로 보내도 어색하지 않은 완성형 한국어 문장으로 작성한다.
- 기존 질문과 의미가 겹치면 제외한다.
- cloud LLM temperature 기본값은 `1.2`로 두어 질문 다양성을 확보한다.
- local LLM은 JSON 안정성과 속도를 위해 `temperature=0.7`, `top_p=0.9`를 기본으로 둔다.
- 토큰 절약을 위해 prompt는 짧게 유지하고, 출력 필드는 `depth`, `text`, `meta` 중심으로 제한한다.
- 기본 provider mode는 `auto`이며, local LLM 실패 시 cloud LLM으로 fallback한다.

## 검증 기준

- 관계와 주제가 질문에 반영되는가?
- 고령 사용자가 이해하기 쉬운가?
- 질문이 과도하게 유도적이거나 부담스럽지 않은가?
- `light`, `medium`, `deep` 각각 3개씩 반환되는가?
- JSON 배열이 비어 있지 않은가?
