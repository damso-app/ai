# Vibe Coding 제출 정리 Skill

이 폴더는 K-AI 콘텐츠 공모전 참가신청서의 `프로그램 및 AI 활용 설명` 항목을 작성하기 위한 기록 공간이다.

## 목적

- 바이브코딩 방식으로 개발한 전체 과정을 순서대로 설명한다.
- 개발 과정에서 사용한 프롬프트와 AI 도구의 역할을 누락 없이 정리한다.
- `살아있는 회고록` AI 기능의 핵심 기술, 데이터, 검증 결과를 제출 문서에 옮기기 쉽게 보관한다.

## 참가신청서 대응 항목

| 참가신청서 항목 | 이 폴더에서 참고할 문서 |
|---|---|
| 프로그램 설명 | `submission-guide.md` |
| 개발과정 | `prompt-log.md` |
| 프롬프트 포함 전체 과정 | `prompt-log.md` |
| AI 활용 설명 | `submission-guide.md` |
| 활용 데이터 | `submission-guide.md` |
| 차별성 | `submission-guide.md` |
| 기대 효과/향후 계획 | `submission-guide.md` |

## 제출 시 핵심 메시지

`살아있는 회고록`은 가족이 보낸 질문에 부모님이 영상으로 답하면, AI가 한국어 STT, 요약, 명대사, 감정 태그, 민감정보 검토, 후속 질문, 네컷 메타데이터, 질문/자막 오버레이 영상을 자동 생성하는 가족 회고록 제작 솔루션이다.

## 현재 검증 완료 항목

- Public Funnel endpoint: `https://eiden-main-gpu.tailf7cde3.ts.net/api/v1/ai`
- AI-002 업로드 STT: `POST /api/v1/ai/stt/transcribe-file`
- AI-011 업로드 영상 오버레이: `POST /api/v1/ai/overlay/subtitle-file`
- Redis 기반 비동기 job: `POST /api/v1/ai/jobs`, `GET /api/v1/ai/jobs/{job_id}`
- 비-health API key 인증

## 작성 규칙

- 비밀키, `.env`, 원본 영상, 모델 체크포인트는 문서에 포함하지 않는다.
- 실제 제출 문서에는 기술명과 역할은 적되 API key, 내부 경로, 개인정보는 제거한다.
- 테스트 결과는 `tmp/`에만 보관하며 git에 올리지 않는다.
