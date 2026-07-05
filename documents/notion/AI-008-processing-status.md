# AI-008 처리 상태 산출

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/status/calculate`, `GET /api/v1/ai/jobs/{job_id}` |
| Source | `source/status` |
| Skill | `skills/status` |

## 목적

업로드부터 STT, LLM 정리, 다이어리 생성까지의 진행 상태를 표준 상태값으로 반환한다. `POST /api/v1/ai/status/calculate`는 상태 계산용이고, `GET /api/v1/ai/jobs/{job_id}`는 내부 queue에 등록된 실제 AI 작업 상태/결과 조회용이다.

## 입력

```json
{
  "jobId": "job_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "completedSteps": ["upload", "stt", "summary", "quotes", "emotion_tags", "diary"],
  "reviewRequired": false
}
```

## 출력

```json
{
  "jobId": "job_001",
  "status": "completed",
  "progress": 100,
  "currentStepLabel": "AI 처리 완료",
  "estimatedRemainingSeconds": 0,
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

## 상태값

| 상태 | 설명 | 진행률 |
|---|---|---:|
| `uploaded` | 영상 업로드 완료 | 20 |
| `stt_processing` | 음성을 텍스트로 변환 중 | 45 |
| `stt_completed` | STT 변환 완료 | 60 |
| `llm_processing` | 요약과 태그 생성 중 | 75 |
| `diary_generating` | 다이어리 엔트리 생성 중 | 90 |
| `review_required` | 공유 전 검토 필요 | 95 |
| `completed` | AI 처리 완료 | 100 |
| `failed` | 처리 실패 | null |

## 규칙

- 상태값은 정해진 enum만 사용한다.
- 실패 상태에서는 `retryable=true`, `failedStep`을 확장 반환할 수 있다.
- `GET /api/v1/ai/jobs/{job_id}`는 queue에 등록된 job이 있으면 실제 `queued`, `processing`, `completed`, `failed` 상태와 결과를 반환한다.
- 상태만 계산해야 하는 경우에는 `POST /api/v1/ai/status/calculate`를 사용한다.
- 진행률은 사용자 안내용 참고값이다.

## 검증 기준

- completed steps 조합에 맞는 상태가 반환되는지 확인한다.
- 검토 필요 플래그가 있으면 `review_required`가 반환되는지 확인한다.
- 실패 단계가 있으면 `failed` 상태가 반환되는지 확인한다.
