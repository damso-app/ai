# 바이브코딩 프롬프트 및 개발 과정 기록

## 1. 개발 방식

본 프로젝트는 사용자가 기능 요구사항을 자연어로 제시하고, Codex가 폴더 구조 설계, 기능명세서 작성, AI 기능 구현, API endpoint 연결, Docker/Redis/Funnel 배포 보조, 테스트 검증을 순차적으로 수행하는 바이브코딩 방식으로 개발했다.

작업 범위는 `/ai` 폴더로 제한했으며 `/backend`, `/frontend`는 열람하거나 수정하지 않았다.

## 2. 주요 개발 지시 프롬프트 요약

### 프로젝트 구조 세팅

```text
ai 폴더 안에 api, source, documents, data, server, skills 구조를 만들고,
documents에는 기능별 AI 기능명세서를 md 파일로 정리한다.
backend/frontend는 절대 열람하지 않는다.
```

결과:

- `documents/features/AI-001~AI-011` 기능명세 작성
- `api/`, `source/`, `skills/`, `server/` 역할 분리
- `data/`, `tmp/`, `source/models/`, `.env` git 제외

### AI-001 질문 추천

```text
사용자 가족 관계와 대화내용을 입력으로 받아 LLM이 질문 추천 리스트를 만든다.
가벼운 질문, 중간 질문, 무거운 질문을 각각 3개씩 추천하고,
출력은 정형화된 JSON으로 반환한다.
OpenRouter free 모델을 사용하되 토큰 수를 줄인다.
```

결과:

- OpenRouter LLM + JSON schema output parser 구현
- local LLM 우선, cloud LLM fallback 전략 문서화
- `questions[].depth`, `questions[].text` 구조 검증

### AI-002~AI-009 영상 답변 처리

```text
답변 영상/음성을 입력받으면 STT를 수행하고,
그 transcript를 기반으로 요약, 명대사, 감정 태그, 후속 질문,
민감정보 검토, 처리상태, 네컷 메타데이터를 함께 반환한다.
```

결과:

- AI-002 local faster-whisper GPU STT 구현
- OpenRouter STT fallback 구현
- AI-002 호출 시 AI-003~AI-009 pipeline 결과 동시 반환
- Redis 기반 비동기 job queue 구현

### AI-011 질문/자막 오버레이

```text
STT transcript와 timestamp를 기반으로 영상에 질문과 자막을 오버레이한다.
질문은 계속 표시하고, 자막은 발화 시점에 맞춘다.
폰트는 배민 주아체 계열, 자막은 둥근 고딕 계열, 색상은 아이보리와 금색 노랑을 쓴다.
Namo Turn Detector를 whisper와 결합하고 병렬 처리한다.
```

결과:

- FFmpeg drawtext 기반 영상 렌더링 구현
- 질문 상단 중앙 고정, 반투명 검정 배경 적용
- 자막 중앙 하단 표시, `#E4CD34` 색상 적용
- `videosdk-live/Namo-Turn-Detector-v1-Multilingual` 기반 caption segmentation
- whisper STT와 Namo model prewarm 병렬화

### 운영/인프라

```text
앱서버가 영상 파일을 AI 서버에 보내면 AI 서버가 처리하고 결과를 반환한다.
Object Storage + AI Job Queue + callback/polling 구조로 운영할 수 있게 한다.
외부 통신은 Vercel 대신 Tailscale Funnel을 사용한다.
```

결과:

- Redis queue 기반 `POST /api/v1/ai/jobs`
- callback/polling 구조 문서화
- Docker 컨테이너 `8000:8000` 포트 매핑
- Tailscale Funnel `https://eiden-main-gpu.tailf7cde3.ts.net` 연결
- 비-health API key 인증 추가

## 3. 런타임 LLM 프롬프트

현재 런타임에서 직접 LLM을 호출하는 핵심 기능은 AI-001 질문 추천이다.

### System Prompt

```text
너는 팀 담소의 앱 '살아있는 회고록'에서 가족 인터뷰 질문을 추천하는 AI다.
따뜻하지만 과장하지 말고, 고령 사용자도 이해할 쉬운 한국어를 쓴다.
응답은 JSON 객체만 반환한다.
```

### Few-shot User

```text
보내는 사람: 최대현(아들)
받는 사람: 최미정(어머니)
현재 질문: 자녀와 함께한 저녁 중 가장 기억나는 순간은 언제였나요?
대화내용: 엄마는 저녁에 조용히 앉아 있을 때가 제일 편하다고 했다.
기존 질문: 요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?
```

### Few-shot Assistant

```json
{
  "questions": [
    {"depth": "light", "text": "요즘 하루 중 가장 마음이 편안한 순간은 언제예요?"},
    {"depth": "light", "text": "최근에 작지만 기분 좋았던 일은 무엇이었나요?"},
    {"depth": "light", "text": "요즘 집에서 가장 좋아하는 시간은 언제인가요?"},
    {"depth": "medium", "text": "어머니가 젊었을 때 가장 오래 기억나는 하루는 언제였나요?"},
    {"depth": "medium", "text": "가족과 함께한 시간 중 아직도 선명한 장면은 무엇인가요?"},
    {"depth": "medium", "text": "어머니를 가장 많이 웃게 했던 사람이나 순간은 무엇이었나요?"},
    {"depth": "deep", "text": "가족에게 오래 기억되었으면 하는 어머니의 마음은 무엇인가요?"},
    {"depth": "deep", "text": "살아오면서 어머니를 버티게 해준 말이나 믿음은 무엇이었나요?"},
    {"depth": "deep", "text": "자녀에게 꼭 남기고 싶은 삶의 태도가 있다면 무엇인가요?"}
  ]
}
```

### Runtime User Prompt Template

```text
보내는 사람: {send_user}({send_role})
받는 사람: {receive_user}({receive_role})
현재 질문: {question}
대화내용: {conversation}
기존 질문: {existing_questions}

조건:
- light, medium, deep 각각 3개씩 총 9개
- 질문은 한 문장, 45자 이내 권장
- 기존 질문과 중복 금지
- 너무 무거운 질문은 deep에만 배치
- 출력 형식: LangChain PydanticOutputParser 또는 JSON schema instructions
```

## 4. Output Parser

AI-001은 아래 JSON schema를 사용해 LLM 출력을 검증한다.

```json
{
  "questions": [
    {
      "depth": "light|medium|deep",
      "text": "한국어 질문 한 문장"
    }
  ]
}
```

검증 규칙:

- 질문은 총 9개
- `light`, `medium`, `deep` 각 3개
- `text`는 4자 이상 80자 이하
- 추가 필드는 허용하지 않음
- 파싱 실패 시 fallback 질문으로 보정

## 5. 최종 검증 로그

2026-07-06 기준 최종 외부 endpoint 검증:

| 항목 | 결과 |
|---|---|
| Funnel health | `GET /api/v1/ai/health` 200 OK |
| 인증 없는 비-health API | 401 반환 |
| 인증 있는 비-health API | 정상 라우팅 |
| AI-002 STT upload | 200 OK |
| AI-002 provider | local faster-whisper GPU |
| AI-002 fallback | false |
| AI-002 후속 결과 | AI-003~AI-009 포함 |
| AI-011 overlay upload | 200 OK |
| AI-011 output | `/workspace/tmp/FINAL-FUNNEL-AI011-overlay.mp4` |
| AI-011 caption segmentation | Namo Turn Detector, 14 segments |

테스트 산출물:

- `/home/medisc/eiden/DAMSO-APP/ai/tmp/FINAL-FUNNEL-AI002-STT.json`
- `/home/medisc/eiden/DAMSO-APP/ai/tmp/FINAL-FUNNEL-AI011-OVERLAY.json`
- `/home/medisc/eiden/DAMSO-APP/ai/tmp/FINAL-FUNNEL-AI011-overlay.mp4`
- `/home/medisc/eiden/DAMSO-APP/ai/tmp/FINAL-FUNNEL-AI011-overlay-frame.jpg`

위 산출물은 로컬 검증용이며 git에 포함하지 않는다.
