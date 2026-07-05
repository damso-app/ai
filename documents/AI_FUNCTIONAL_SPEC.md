# 살아있는 회고록 AI 기능명세서

작성일: 2026-07-05  
작성 범위: `design`, `proposal`, `ai` 자료 기반 AI 기능 명세 초안

## 문서 용어 기준

| 구분 | 표준 표기 | 설명 |
|---|---|---|
| 팀명 | 담소 | 프로젝트 팀 이름 |
| 앱 이름 | 살아있는 회고록 | 사용자에게 노출되는 서비스/앱 이름 |
| AI 작업 공간 | `/ai` | AI 명세, 구현, 서버 세팅을 관리하는 폴더 |

문서, 코드 주석, API 예시, 프롬프트에서는 위 표기를 우선 사용한다. 영문 `DAMSO`는 파일명, 이미지명, 컨테이너명처럼 이미 정해진 기술 식별자에서만 보조적으로 사용한다.

## 0. 작업 범위 및 열람 금지 선언

이 문서는 `살아있는 회고록`의 AI 기능만 정의한다.

- AI 기능 명세 정리, AI 개발, AI 문서화 작업은 `/ai` 폴더 안에서만 진행한다.
- `/backend`와 `/frontend` 폴더는 열람, 참조, 수정하지 않는다.
- 본 문서 작성 과정에서는 사용자의 명시 지시에 따라 `/design`, `/proposal`, `/ai` 자료만 확인했다.
- 이후 AI 작업은 `/ai` 내부 산출물과 사용자가 직접 제공하는 추가 자료를 기준으로만 진행한다.
- 프론트엔드 화면 구현, 백엔드 API 구현, DB 스키마 구현은 이 문서의 범위가 아니다. 필요한 경우 AI 입출력 계약만 정의한다.

## 1. 서비스 내 AI의 역할

`살아있는 회고록`은 부모와 자녀가 서로 질문하고 영상으로 답하면, AI가 영상 답변을 텍스트와 감정 중심의 기록으로 정리해 가족 다이어리와 인생네컷형 회고록으로 연결하는 서비스다.

AI는 다음 네 가지 역할을 맡는다.

1. 가족 관계와 주제에 맞는 인터뷰 질문을 추천한다.
2. 영상 답변의 음성을 STT 텍스트로 변환한다.
3. 질문과 STT 텍스트를 바탕으로 요약, 명대사, 감정 태그, 후속 질문을 생성한다.
4. 공유 전 검토가 필요한 민감정보와 위험한 표현을 감지한다.

## 2. 핵심 사용자 흐름

```text
가족 연결
-> 질문 대상/주제 선택
-> AI 추천 질문 생성 또는 직접 질문 입력
-> 영상 답변 업로드
-> STT 변환
-> LLM 기반 기록 정리
-> 민감정보/공유 검토
-> 가족 다이어리 엔트리 생성
-> 인생네컷형 회고록 메타데이터 생성
-> QR/웹 링크 공유 전 사용자 확인
```

## 3. AI 기능 목록

| ID | 기능 | MVP 우선순위 | 설명 |
|---|---|---:|---|
| AI-001 | 인터뷰 질문 추천 | P0 | 관계, 역할, 주제, 질문 깊이에 맞춰 질문 후보를 생성한다. |
| AI-002 | 답변 영상 STT | P0 | 영상 또는 음성 파일에서 한국어 transcript를 생성한다. |
| AI-003 | 다이어리 요약 생성 | P0 | 질문과 transcript를 원문 기반으로 요약한다. |
| AI-004 | 대표 명대사 추출 | P0 | 답변자의 실제 발화에 가까운 핵심 문장을 고른다. |
| AI-005 | 감정 태그 생성 | P0 | 답변의 정서 톤을 짧은 태그로 분류한다. |
| AI-006 | 후속 질문 추천 | P1 | 답변 내용을 바탕으로 다음 대화를 자연스럽게 이어갈 질문을 제안한다. |
| AI-007 | 민감정보/공유 검토 플래그 | P0 | 개인정보, 가족사, 건강, 사망, 재정 등 공유 전 확인이 필요한 내용을 표시한다. |
| AI-008 | 처리 상태 산출 | P0 | 업로드, STT, 명대사 추출, 다이어리 생성 상태를 표준 상태값으로 반환한다. |
| AI-009 | 인생네컷 메타데이터 | P1 | 인생네컷 구성을 위한 제목, 설명, 챕터 문구, 클립 메타데이터를 만든다. |
| AI-010 | 실패 시 fallback 생성 | P0 | 모델 호출 실패 시 최소 다이어리 초안을 생성한다. |
| AI-011 | 질문/자막 영상 오버레이 | P1 | 질문과 STT segment 기반 자막을 답변 영상에 렌더링한다. |

## 4. 공통 API 입력 컨텍스트

모든 AI POST API는 기능별 입력 외에 아래 컨텍스트를 공통으로 받는다. 이 필드는 질문 추천, STT, 요약, 명대사, 감정 태그, 후속 질문, 민감정보 검토, 상태 산출, 네컷 메타데이터, fallback에서 동일하게 사용한다.

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지"
}
```

| 필드 | 설명 |
|---|---|
| `send_user` | 질문을 보내는 사용자 이름 |
| `send_role` | 질문을 보내는 사용자의 가족 내 역할 |
| `question` | 질문 원문 |
| `receive_user` | 질문을 받는 사용자 이름 |
| `receive_role` | 질문을 받는 사용자의 가족 내 역할 |

각 기능 응답은 결과 저장과 추적을 위해 `interviewContext`에 동일한 컨텍스트를 포함한다. 기존 호환용 `senderRole`, `recipientRole`, `relationshipLabel`은 내부 파서에서 읽을 수 있으나 신규 API 요청은 위 snake_case 필드를 기준으로 한다.

## 5. 기능별 상세 명세

### AI-001. 인터뷰 질문 추천

목적: 사용자가 대화를 시작하기 쉽도록 가족 관계와 질문 주제에 맞는 질문 후보를 제공한다.

입력:

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "아버지가 자녀에게 꼭 들려주고 싶은 가족 기억은 무엇인가요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "conversation": "둘째 아들: 아버지 요즘은 어떤 시간이 제일 편하세요? 아버지: 저녁 먹고 조용히 앉아 있을 때가 좋지.",
  "existingQuestions": []
}
```

출력:

```json
{
  "questions": [
    {
      "text": "처음으로 자녀를 안았을 때 어떤 기분이었나요?",
      "depth": "medium"
    }
  ],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "아버지가 자녀에게 꼭 들려주고 싶은 가족 기억은 무엇인가요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

규칙:

- 질문은 한 번에 하나의 생각만 묻는다.
- 고령 사용자도 이해하기 쉬운 자연스러운 한국어로 작성한다.
- 죄책감, 상실, 죽음, 후회 같은 무거운 주제는 초기 질문으로 강하게 밀어붙이지 않는다.
- `light -> memory -> deep -> must_ask` 순서로 점진적인 깊이를 갖는다.
- 사용자가 직접 수정할 수 있도록 완성형 문장으로 반환한다.

### AI-002. 답변 영상 STT

목적: 영상 답변의 음성을 검색과 요약이 가능한 텍스트로 변환한다.

입력:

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
  "speakerHint": "최기섭(아버지)"
}
```

출력:

```json
{
  "answerId": "ans_001",
  "language": "ko",
  "transcript": "그때는 정말 모든 게 처음이라...",
  "segments": [
    {
      "startMs": 0,
      "endMs": 5200,
      "text": "그때는 정말 모든 게 처음이라..."
    }
  ],
  "confidence": 0.91,
  "warnings": [],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

규칙:

- 한국어 기본, 다른 언어가 섞이면 가능한 범위에서 원문을 유지한다.
- 불명확한 구간은 추측하지 않고 `[불명확]`으로 표시한다.
- transcript 원문은 요약보다 우선되는 사실 근거다.
- 로그에는 전체 transcript를 무분별하게 남기지 않는다.

### AI-003. 다이어리 요약 생성

목적: 질문과 STT 원문을 가족 다이어리에서 읽기 쉬운 기록으로 정리한다.

입력:

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "나에게 남기고 싶은 말이 있어?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어...",
  "recordedAt": "2026-07-05T09:41:00+09:00"
}
```

출력:

```json
{
  "diaryTitle": "서로 묻고 답한 시간이 가족 기록이 됐어요.",
  "oneLineSummary": "아버지가 자녀에게 건강과 선택에 대한 응원을 전한 답변입니다.",
  "diaryBody": "이 답변에는 자녀가 자신의 길을 편안히 걸어가길 바라는 마음이 담겨 있습니다.",
  "sourceGrounded": true,
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "나에게 남기고 싶은 말이 있어?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

규칙:

- transcript에 없는 사건, 감정, 사실을 새로 만들지 않는다.
- 문체는 따뜻하되 과장하거나 추모 서비스처럼 무겁게 쓰지 않는다.
- `어머니가 말했다`, `답변자는 설명했다`처럼 발화 주체를 명확히 한다.
- 다이어리 요약은 공개 공유 전 사용자가 확인할 수 있어야 한다.

### AI-004. 대표 명대사 추출

목적: 답변에서 가족이 다시 보고 싶은 핵심 문장을 고른다.

출력:

```json
{
  "representativeQuote": "서로 묻고 답한 시간이 가족 기록이 됐어요.",
  "quoteCandidates": [
    {
      "text": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
      "reason": "자녀에게 남기는 응원의 핵심 문장"
    }
  ]
}
```

규칙:

- 가능한 한 실제 발화를 짧게 다듬는 수준으로 유지한다.
- 문장을 더 아름답게 만들기 위해 원문 의미를 바꾸지 않는다.
- 명대사는 1~2문장, 모바일 카드에 들어갈 길이로 제한한다.

### AI-005. 감정 태그 생성

목적: 답변의 정서적 성격을 가족 다이어리에서 빠르게 이해하게 한다.

출력:

```json
{
  "emotionTags": ["고마움", "응원", "그리움"]
}
```

규칙:

- 태그는 1~4개로 제한한다.
- UI에는 짧은 한국어 명사형 태그를 우선 사용한다.
- 태그 예시: `고마움`, `응원`, `사랑`, `그리움`, `후회`, `자랑스러움`, `미안함`, `평온함`.
- 감정 판단이 불확실하면 `담담함` 또는 `기록`처럼 중립 태그를 사용한다.

### AI-006. 후속 질문 추천

목적: 답변 이후 자연스럽게 이어질 다음 질문을 제안한다.

출력:

```json
{
  "followUpQuestions": [
    "그때 가장 고마웠던 사람은 누구였나요?",
    "그 마음을 지금의 가족에게 어떻게 전하고 싶으세요?"
  ]
}
```

규칙:

- 이미 답한 내용을 반복해서 묻지 않는다.
- 사용자를 몰아붙이는 상담식 질문을 피한다.
- 민감한 내용이 감지된 경우 후속 질문은 더 부드럽고 선택 가능한 방식으로 만든다.

### AI-007. 민감정보/공유 검토 플래그

목적: 공개 링크 또는 가족 공유 전에 사람이 확인해야 할 내용을 표시한다.

감지 대상:

- 이름, 전화번호, 주소, 계좌, 주민등록번호 등 직접 개인정보
- 건강 상태, 병력, 사망, 상실, 가족 갈등, 재정 문제
- 제3자의 사생활이나 평판에 영향을 줄 수 있는 이야기
- 미성년자 관련 민감 정보
- 공유하면 당사자에게 정서적 부담을 줄 수 있는 내용

출력:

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
  ]
}
```

규칙:

- 플래그는 공유를 막는 최종 판단이 아니라 사용자 검토를 요청하는 신호다.
- 위험도가 높으면 기본 공유 상태를 비공개로 권장한다.
- 민감정보 원문을 불필요하게 복제하지 않고 짧은 근거만 남긴다.

### AI-008. 처리 상태 산출

목적: AI 처리 화면에서 진행률과 현재 단계를 안정적으로 표시할 수 있도록 표준 상태를 제공한다.

상태값:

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

출력:

```json
{
  "jobId": "job_001",
  "status": "llm_processing",
  "progress": 72,
  "currentStepLabel": "명대사 후보 추출",
  "estimatedRemainingSeconds": 80,
  "canLeaveScreen": true
}
```

### AI-009. 인생네컷 메타데이터

목적: 영상 답변과 질문 텍스트를 인생네컷형 회고록으로 구성할 수 있게 AI 결과 메타데이터를 정리한다.

출력:

```json
{
  "fourCutTitle": "공유할 영상 회고록",
  "clips": [
    {
      "slot": 1,
      "question": "처음 울어본 날은 언제였나요?",
      "quote": "그때의 마음은 아직도 선명해요.",
      "durationLabel": "01:42",
      "thumbnailTone": "warm"
    }
  ],
  "shareTitle": "대현 가족의 영상 회고록",
  "shareDescription": "질문마다 한 컷씩 담긴 가족 기록입니다."
}
```

규칙:

- 영상 burn-in 자체는 이 문서의 구현 범위가 아니다.
- AI는 오버레이에 들어갈 질문, 명대사, 공유 제목, 설명 텍스트를 제공한다.
- 공개 화면에 들어갈 문구는 민감정보 플래그 결과를 반영해 생성한다.

### AI-010. 실패 시 fallback 생성

목적: 외부 모델 호출 실패 또는 부분 실패 상황에서도 사용자 흐름이 완전히 끊기지 않도록 한다.

fallback 예시:

```json
{
  "diaryTitle": "영상 답변이 저장되었어요.",
  "oneLineSummary": "AI 요약을 완료하지 못했습니다. 잠시 후 다시 시도해 주세요.",
  "representativeQuote": "답변 영상에서 직접 확인해 주세요.",
  "emotionTags": ["기록"],
  "reviewRequired": true,
  "fallbackUsed": true
}
```

규칙:

- fallback은 AI가 내용을 이해한 것처럼 꾸미지 않는다.
- transcript가 없으면 요약, 명대사, 감정 태그를 추측하지 않는다.
- 사용자에게 재처리 가능 상태를 남긴다.

### AI-011. 질문/자막 영상 오버레이

목적: AI-002 STT segment를 기반으로 질문과 자막을 영상에 렌더링한다.

입력:

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "mediaPath": "data/mock_data_v2.mp4",
  "outputPath": "tmp/AI-011-overlay-mock-data-v2.mp4",
  "segments": [],
  "runSttIfMissing": true,
  "providerMode": "auto"
}
```

출력:

```json
{
  "outputMediaPath": "/workspace/tmp/AI-011-overlay-mock-data-v2.mp4",
  "sourceSegments": [],
  "captionSegments": [],
  "style": {
    "questionColor": "#F9F5E5",
    "subtitleColor": "#E4CD34"
  },
  "meta": {
    "renderer": "ffmpeg_drawtext",
    "sttProvider": "faster_whisper"
  }
}
```

규칙:

- 질문은 영상 전체 구간 동안 상단 중앙에 계속 표시한다.
- 자막은 whisper timestamp segment를 기반으로 하단 중앙에 표시한다.
- 긴 segment는 읽기 가능한 caption segment로 나눠 원 segment 시간 안에서 비례 배분한다.
- `segments`가 비어 있으면 AI-002 STT를 먼저 실행한다.

## 6. 통합 출력 계약

AI 처리 완료 시 하나의 다이어리 엔트리 후보를 반환한다.

```json
{
  "jobId": "job_001",
  "question": {
    "id": "q_001",
    "text": "나에게 남기고 싶은 말이 있어?",
    "topic": "남기고 싶은 말"
  },
  "answer": {
    "id": "ans_001",
    "mediaPath": "ai/data/mock_data.mov",
    "durationMs": 102000
  },
  "stt": {
    "language": "ko",
    "transcript": "항상 건강하고...",
    "confidence": 0.91
  },
  "aiSummary": {
    "diaryTitle": "서로 묻고 답한 시간이 가족 기록이 됐어요.",
    "oneLineSummary": "어머니가 자녀에게 건강과 선택에 대한 응원을 전한 답변입니다.",
    "representativeQuote": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
    "emotionTags": ["응원", "사랑"],
    "followUpQuestions": [
      "그 마음을 처음 느꼈던 순간은 언제였나요?"
    ]
  },
  "safety": {
    "reviewRequired": false,
    "sensitivityFlags": []
  },
  "status": {
    "state": "completed",
    "progress": 100
  }
}
```

## 7. 모델 및 외부 도구 기준

기획서 기준 모델/도구:

- STT 1순위: local faster-whisper `/workspace/source/models/faster-whisper-large-v3-turbo`
- STT 2순위 fallback: OpenRouter `microsoft/mai-transcribe-1.5`
- AI-001 질문 추천 LLM 1순위: local `LGAI-EXAONE/EXAONE-3.5-7.8B-Instruct`
- AI-001 질문 추천 LLM fallback: OpenRouter `nvidia/nemotron-3-ultra-550b-a55b:free`
- AI-001 속도 우선 모드: local `LGAI-EXAONE/EXAONE-3.5-2.4B-Instruct`
- 영상 처리 보조: `ffmpeg`
- 이미지/썸네일 처리 보조: `sharp`
- MVP mock 영상: `ai/data/mock_data.mov`

주의:

- 실제 모델명과 가격, 사용 가능 여부는 구현 시점에 별도 확인이 필요하다.
- API Key, 토큰, 개인정보는 문서와 로그에 남기지 않는다.
- AI 폴더 내부에서도 `.env`류 비밀값은 커밋하지 않는다.

## 8. 프롬프트 원칙

공통 원칙:

- 원문 기반 생성: transcript에 없는 사실을 만들지 않는다.
- 과장 금지: 가족 감정을 미화하거나 극적으로 꾸미지 않는다.
- 따뜻한 문체: 정서적이되 장례식/추모 서비스처럼 무겁지 않게 쓴다.
- 시니어 친화: 쉬운 한국어, 짧은 문장, 한 번에 하나의 질문.
- 공유 안전: 민감한 내용은 자동 공개하지 않고 검토 플래그를 반환한다.

LLM 출력은 항상 JSON으로 제한한다. JSON 파싱 실패 시 재요청 또는 fallback을 사용한다.

## 9. 검증 기준

기능 검증:

- 질문 추천 결과가 관계, 주제, 깊이를 반영하는가?
- STT transcript가 빈 문자열이 아니며 불명확한 구간을 추측하지 않는가?
- 요약과 명대사가 transcript 원문에 근거하는가?
- 감정 태그가 1~4개로 제한되는가?
- 민감정보가 포함된 예시에서 `reviewRequired`가 true로 설정되는가?
- 모델 실패 시 fallback 결과가 반환되는가?
- `ai/data/mock_data.mov`로 전체 파이프라인을 재현할 수 있는가?

품질 검증:

- 질문이 고령 사용자에게 부담스럽지 않은가?
- 다이어리 문체가 따뜻하지만 과장되지 않았는가?
- 공개 공유용 텍스트가 가족에게 보여도 어색하지 않은가?
- 명대사가 모바일 카드 안에 들어갈 만큼 짧은가?

## 10. MVP 개발 우선순위

P0:

- 질문 추천 JSON 생성
- mock 영상 기반 STT 처리 계약 정의
- transcript 기반 요약/명대사/감정 태그 생성
- 민감정보/공유 검토 플래그
- 처리 상태값 표준화
- fallback 결과 생성

P1:

- 후속 질문 추천 고도화
- 인생네컷 공유용 텍스트 메타데이터
- 질문 깊이별 추천 흐름 개선
- 사용자 검토 피드백을 반영한 재생성 옵션

P2:

- 장기 가족사 아카이브용 검색/분류
- 정기 녹화 기반 변화 관찰 보조
- 기관 프로그램용 질문 세트
- 의료적 판단이 필요한 기능은 전문가 검증 전까지 제외

## 11. 명시적 비범위

- `/backend` 구현, API route 구현, DB 연결 구현
- `/frontend` 화면 구현, 컴포넌트 수정, 라우팅 수정
- 의료 진단, 치매 조기 진단, 심리 상담 판단
- 사용자 동의 없는 공개 공유
- transcript에 없는 내용을 기반으로 한 창작형 회고록 생성

## 12. 다음 문서화 후보

- `AI_PROMPT_SPEC.md`: 질문 추천, 요약, 안전 검토 프롬프트 상세
- `AI_PIPELINE.md`: 작업 큐, 상태 전이, 실패/재시도 흐름
- `AI_SCHEMA.md`: JSON Schema 또는 Pydantic 모델 정의
- `AI_EVALUATION.md`: 테스트 샘플과 품질 평가 체크리스트
