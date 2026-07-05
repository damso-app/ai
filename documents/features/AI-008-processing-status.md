# AI-008 처리 상태 산출

## 목적

업로드부터 STT, LLM 정리, 다이어리 생성까지의 진행 상태를 표준 상태값으로 제공한다.

## 상태값

| 상태 | 설명 | 권장 진행률 |
|---|---|---:|
| `uploaded` | 영상 업로드 완료 | 20 |
| `stt_processing` | 음성을 텍스트로 변환 중 | 45 |
| `stt_completed` | STT 변환 완료 | 60 |
| `llm_processing` | 요약, 명대사, 감정 태그 생성 중 | 75 |
| `diary_generating` | 다이어리 엔트리 생성 중 | 90 |
| `review_required` | 공유 전 검토 필요 | 95 |
| `completed` | AI 처리 완료 | 100 |
| `failed` | 처리 실패 | null |

## 입력

```json
{
  "jobId": "job_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "completedSteps": ["upload", "stt", "summary"],
  "reviewRequired": false
}
```

## 출력

```json
{
  "jobId": "job_001",
  "status": "llm_processing",
  "progress": 72,
  "currentStepLabel": "명대사 후보 추출",
  "estimatedRemainingSeconds": 80,
  "canLeaveScreen": true,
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

- 상태값은 정해진 enum만 사용한다.
- 모든 POST API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- `GET /api/v1/ai/jobs/{job_id}`는 내부 queue에 등록된 실제 job 상태/결과를 조회한다.
- 상태만 계산해야 하는 경우에는 `POST /api/v1/ai/status/calculate`를 사용한다.
- 진행률은 사용자에게 보여주는 참고값이며 실제 처리 시간과 완전히 일치할 필요는 없다.
- 실패 시 재시도 가능 여부와 실패 원인을 별도 필드로 확장할 수 있다.

## 검증 기준

- 모든 처리 단계가 상태값으로 표현되는가?
- 화면을 떠나도 되는지 `canLeaveScreen`으로 안내되는가?
- 실패 상태에서 fallback 또는 재처리 흐름으로 이어질 수 있는가?
