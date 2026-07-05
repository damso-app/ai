# Safety Skill

공유 전 검토가 필요한 민감정보와 위험 표현을 감지하는 기능을 실험하는 폴더다.

기준 문서: `documents/features/AI-007-safety-review.md`

## 담당 범위

- 개인정보, 건강, 가족 갈등, 재정, 사망/상실 언급 감지
- `reviewRequired` 판단
- 공유 전 안내 문구 생성
- 민감 원문 복제 최소화

## 실행

```bash
python skills/safety/run_review.py
```
