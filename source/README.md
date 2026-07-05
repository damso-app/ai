# AI Source 폴더

이 폴더는 실제 AI 기능 구현 코드를 두는 공간이다.

## 역할

- STT, 요약, 키워드/태그, 안전 검토 등 재사용 가능한 로직을 구현한다.
- `api/`와 `skills/`에서 공통으로 호출할 수 있는 순수 기능 단위 코드를 둔다.
- 프론트엔드/백엔드 구현에 직접 의존하지 않는다.

## 추천 구조

```text
source/
├── stt/          음성/영상 transcript 처리
├── summary/      요약, 명대사, 후속 질문 생성
├── keyword/      감정 태그, 키워드 추출
├── safety/       민감정보/공유 검토
├── fourcut/      인생네컷 메타데이터 생성
├── overlay/      질문/자막 영상 오버레이 렌더링
├── question/     인터뷰 질문 추천
├── pipeline/     AI-002 이후 후속 기능 일괄 실행
├── jobs/         비동기 AI 작업 queue/worker
└── common/       공통 타입, 설정, JSON 파싱, fallback
```

## 작성 규칙

- 기능명세는 `documents/features/`를 우선 기준으로 삼는다.
- 모델 호출 실패 시 fallback을 제공한다.
- API Key와 개인정보는 코드, 로그, 문서에 남기지 않는다.
