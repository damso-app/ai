# COMMON 공통 API 입력 계약

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Team | 담소 |
| App | 살아있는 회고록 |
| Scope | AI API 공통 입력/응답 컨텍스트 |
| Priority | P0 |

## 목적

모든 AI 기능이 “누가 누구에게 어떤 질문을 보내는지”를 같은 방식으로 이해하고, 결과 저장 시에도 같은 관계 정보를 잃지 않도록 한다.

## 공통 입력 필드

| 필드 | 타입 | 필수 | 설명 |
|---|---|---:|---|
| `send_user` | string | Y | 질문을 보내는 사용자 이름 |
| `send_role` | string | Y | 질문을 보내는 사용자의 가족 내 역할 |
| `question` | string | Y | 답변자가 응답할 질문 원문 |
| `receive_user` | string | Y | 질문을 받는 사용자 이름 |
| `receive_role` | string | Y | 질문을 받는 사용자의 가족 내 역할 |

## 공통 입력 예시

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지"
}
```

## 공통 응답 필드

```json
{
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 규칙

- 신규 API 요청은 snake_case 필드를 기준으로 한다.
- 기존 호환을 위해 내부 파서는 `senderRole`, `recipientRole`, `relationshipLabel` 일부를 읽을 수 있다.
- 기능 결과를 개별 JSON으로 저장해도 `interviewContext`만 있으면 질문/답변 관계를 복원할 수 있어야 한다.
- 민감정보 검토 기능은 컨텍스트 자체를 과도하게 확장하지 않는다.

## 검증 기준

- 모든 POST endpoint가 5개 공통 필드를 받을 수 있다.
- 모든 주요 기능 응답이 `interviewContext`를 포함한다.
- STT 결과에서 생성된 `interviewContext`가 후속 요약, 명대사, 감정 태그, 후속 질문, 안전 검토에 그대로 전달된다.

