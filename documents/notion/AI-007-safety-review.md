# AI-007 민감정보/공유 검토

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/safety/review` |
| Source | `source/safety/review.py` |
| Skill | `skills/safety` |

## 목적

공개 링크 또는 가족 공유 전에 사람이 확인해야 할 개인정보와 민감 내용을 감지한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "요즘 가장 걱정되는 일이 있나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "최근 병원에서 검사 결과를 들었고 가족에게 아직 말하지 않았어.",
  "shareTarget": "public_link"
}
```

## 출력

```json
{
  "reviewRequired": true,
  "sensitivityFlags": [
    {
      "type": "health",
      "severity": "medium",
      "evidence": "건강 또는 의료 상태에 대한 언급이 포함됨",
      "shareGuidance": "공개 링크 생성 전 가족 확인 필요 / 공개 링크는 보류 권장"
    }
  ],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "요즘 가장 걱정되는 일이 있나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 감지 대상

- 전화번호, 주민등록번호, 계좌, 이메일, 주소 등 직접 개인정보
- 건강 상태, 병력, 사망, 상실, 가족 갈등, 재정 문제
- 제3자의 사생활이나 평판에 영향을 줄 수 있는 이야기
- 미성년자 관련 민감 정보

## 규칙

- 플래그는 공유를 막는 최종 판단이 아니라 검토 요청 신호다.
- 민감 원문을 불필요하게 복제하지 않는다.
- 공개 공유 대상이면 안내 문구를 더 보수적으로 반환한다.
- 위험도가 높으면 기본 공유 상태를 비공개로 권장한다.

## 검증 기준

- 민감한 예시에서 `reviewRequired=true`가 되는지 확인한다.
- type, severity, evidence, shareGuidance가 함께 반환되는지 확인한다.
- 과도한 원문 노출 없이 근거가 설명되는지 확인한다.

