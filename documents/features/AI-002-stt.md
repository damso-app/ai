# AI-002 답변 영상 STT

## 목적

답변 영상 또는 음성 파일의 발화를 transcript와 시간 구간으로 변환한다.

## 입력

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "mediaPath": "ai/data/mock_data.mov",
  "language": "ko",
  "speakerHint": "최기섭(아버지)",
  "includeDownstream": true
}
```

## 출력

```json
{
  "answerId": "ans_001",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  },
  "language": "ko",
  "transcript": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
  "segments": [
    {
      "startMs": 0,
      "endMs": 5200,
      "text": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어."
    }
  ],
  "confidence": 0.91,
  "warnings": [],
  "pipelineResults": {
    "AI-003": {
      "diaryTitle": "아버지가 떠올린 가족 기억",
      "oneLineSummary": "아버지가 답변한 내용을 원문 기반으로 요약한 문장입니다."
    },
    "AI-004": {
      "representativeQuote": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어."
    },
    "AI-005": {
      "emotionTags": ["담담함", "기록"]
    },
    "AI-006": {
      "followUpQuestions": ["그 이야기를 떠올리면 가장 선명한 장면은 무엇인가요?"]
    },
    "AI-007": {
      "reviewRequired": false,
      "sensitivityFlags": []
    },
    "AI-008": {
      "status": "completed",
      "progress": 100
    },
    "AI-009": {
      "fourCutTitle": "공유할 영상 회고록",
      "shareRecommended": true
    }
  }
}
```

## 규칙

- 기본 언어는 한국어다.
- `send_user`, `send_role`, `question`, `receive_user`, `receive_role`은 모든 후속 AI 기능의 공통 근거로 함께 전달한다.
- 기본 provider mode는 `auto`다.
- 1순위 STT는 자막용 timestamp segment를 생성하는 local faster-whisper `/workspace/source/models/faster-whisper-large-v3-turbo`다.
- 1순위 실패 시 2순위 OpenRouter `microsoft/mai-transcribe-1.5`로 fallback한다.
- OpenRouter STT는 전체 transcript 확인에는 사용할 수 있으나 현재 연동에서는 세밀한 자막 segment를 기대하지 않는다.
- 불명확한 구간은 추측하지 않고 `[불명확]`으로 표시한다.
- transcript 원문은 요약, 명대사, 감정 태그의 사실 근거로 사용한다.
- 전체 transcript를 로그에 무분별하게 남기지 않는다.
- `includeDownstream` 기본값은 `true`이며, AI-002 호출 응답에 AI-003~AI-009 결과를 `pipelineResults`로 함께 반환한다.
- STT 실패 또는 후속 처리 실패 시 `pipelineResults`에 AI-008 실패 상태와 AI-010 fallback 결과를 반환한다.

## 검증 기준

- transcript가 빈 문자열이 아닌가?
- segment의 시간 순서가 올바른가?
- confidence와 warnings가 함께 반환되는가?
- STT 실패 시 fallback 처리가 가능한 상태를 남기는가?
