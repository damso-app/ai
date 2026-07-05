# AI-005 감정 태그 생성

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P0 |
| Endpoint | `POST /api/v1/ai/keywords/emotion-tags` |
| Source | `source/keyword/emotions.py` |
| Skill | `skills/keyword` |

## 목적

질문과 transcript의 정서적 성격을 짧은 태그와 키워드 후보로 분류한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "다 같이 밥 먹던 시간이 제일 많이 생각나. 조용했지만 참 따뜻했어."
}
```

## 출력

```json
{
  "emotionTags": ["그리움", "평온함", "따뜻함", "가족"],
  "keywordCandidates": ["가족 시간", "추억"],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 처리 방식

1. question과 transcript를 함께 정규화한다.
2. 감정 태그 규칙을 적용한다.
3. 키워드 후보 규칙과 간단한 패턴 추출을 적용한다.
4. 중복을 제거하고 제한 개수만 반환한다.

## 규칙

- 감정 태그는 1~4개로 제한한다.
- 짧은 한국어 명사형을 우선 사용한다.
- 불확실하면 `담담함`, `기록` 같은 중립 태그를 사용한다.
- transcript가 비어 있으면 `기록` 태그와 warning을 반환한다.

## 검증 기준

- 태그 개수가 1~4개인지 확인한다.
- transcript 정서와 태그가 크게 어긋나지 않는지 확인한다.
- UI에 그대로 보여도 자연스러운지 확인한다.

