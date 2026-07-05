# Summary Skill

STT transcript를 가족 다이어리용 요약, 대표 명대사, 후속 질문으로 정리하는 기능을 실험하는 폴더다.

기준 문서:

- `documents/features/AI-003-diary-summary.md`
- `documents/features/AI-004-quote-extraction.md`
- `documents/features/AI-006-follow-up-question.md`

## 담당 범위

- 원문 기반 요약
- 대표 명대사 후보 추출
- 후속 질문 생성
- JSON 출력 안정화

## 실행

```bash
python skills/summary/run_summary.py
python skills/summary/run_quotes.py
python skills/summary/run_followup.py
```
