# AI-005 감정 태그 생성

## 목적

답변의 정서적 성격을 짧은 태그로 분류해 다이어리 필터와 카드 표시에 활용한다.

## 입력

```json
{
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "transcript": "다 같이 밥 먹던 시간이 제일 많이 생각나."
}
```

## 출력

```json
{
  "emotionTags": ["그리움", "가족", "따뜻함"],
  "keywordCandidates": ["식사", "가족 시간"],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "요즘 가장 자주 떠오르는 가족 기억은 무엇인가요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 규칙

- 감정 태그는 1~4개로 제한한다.
- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 짧은 한국어 명사형을 우선 사용한다.
- 불확실한 경우 `담담함`, `기록` 같은 중립 태그를 사용한다.
- 태그 예시: `고마움`, `응원`, `사랑`, `그리움`, `후회`, `미안함`, `평온함`.

## 검증 기준

- 태그 개수가 1~4개인가?
- transcript의 정서와 크게 어긋나지 않는가?
- UI에 그대로 보여도 자연스러운가?
