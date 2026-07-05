# AI-009 인생네컷 메타데이터

## 목적

질문별 영상 클립을 인생네컷형 회고록으로 구성하기 위한 텍스트와 슬롯 메타데이터를 생성한다.

## 입력

```json
{
  "familyLabel": "대현 가족",
  "send_user": "최대현",
  "send_role": "둘째 아들",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "receive_user": "최기섭",
  "receive_role": "아버지",
  "entries": [
    {
      "question": "처음 울어본 날은 언제였나요?",
      "quote": "그때의 마음은 아직도 선명해요.",
      "durationMs": 102000
    }
  ],
  "safety": {
    "reviewRequired": false
  }
}
```

## 출력

```json
{
  "fourCutTitle": "공유할 영상 회고록",
  "shareTitle": "대현 가족의 영상 회고록",
  "shareDescription": "질문마다 한 컷씩 담긴 가족 기록입니다.",
  "clips": [
    {
      "slot": 1,
      "question": "처음 울어본 날은 언제였나요?",
      "quote": "그때의 마음은 아직도 선명해요.",
      "durationLabel": "01:42",
      "thumbnailTone": "warm"
    }
  ],
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 규칙

- AI는 영상 burn-in 자체를 수행하지 않고 메타데이터만 만든다.
- 모든 API 입력은 `send_user`, `send_role`, `question`, `receive_user`, `receive_role`을 공통 필수 컨텍스트로 받는다.
- 공개 화면 문구는 민감정보 검토 결과를 반영한다.
- 질문과 명대사는 모바일 카드에 들어갈 길이로 줄인다.
- slot은 1부터 시작하는 정수로 둔다.

## 검증 기준

- 네컷에 필요한 제목, 설명, clip 정보가 모두 있는가?
- 민감정보 플래그가 있으면 공유 문구가 보수적으로 생성되는가?
- durationLabel 형식이 일관적인가?
