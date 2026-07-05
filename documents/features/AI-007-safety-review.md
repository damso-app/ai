# AI-007 민감정보/공유 검토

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
      "evidence": "건강 상태에 대한 언급이 포함됨",
      "shareGuidance": "공개 링크 생성 전 가족 확인 필요"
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

- 이름, 전화번호, 주소, 계좌, 주민등록번호 등 직접 개인정보
- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 건강 상태, 병력, 사망, 상실, 가족 갈등, 재정 문제
- 제3자의 사생활이나 평판에 영향을 줄 수 있는 이야기
- 미성년자 관련 민감 정보
- 공개 공유 시 정서적 부담이 될 수 있는 내용

## 규칙

- 플래그는 공유를 막는 최종 판단이 아니라 검토 요청 신호다.
- 민감 원문을 불필요하게 복제하지 않는다.
- 위험도가 높으면 기본 공유 상태를 비공개로 권장한다.

## 검증 기준

- 민감한 예시에서 `reviewRequired`가 true가 되는가?
- type, severity, guidance가 함께 반환되는가?
- 과도한 원문 노출 없이 근거가 설명되는가?
