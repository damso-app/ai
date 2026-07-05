# AI-009 인생네컷 메타데이터

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P1 |
| Endpoint | `POST /api/v1/ai/fourcut/metadata` |
| Source | `source/fourcut` |
| Skill | `skills/fourcut` |

## 목적

질문별 영상 클립을 인생네컷형 회고록으로 구성하기 위한 제목, 공유 문구, clip 메타데이터를 생성한다.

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
      "question": "나에게 남기고 싶은 말이 있어?",
      "quote": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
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
      "question": "나에게 남기고 싶은 말이 있어?",
      "quote": "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어.",
      "durationLabel": "01:42",
      "thumbnailTone": "warm"
    }
  ],
  "shareRecommended": true,
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  }
}
```

## 처리 방식

1. 최대 4개의 entry를 clip으로 변환한다.
2. 질문과 quote를 모바일 카드 길이에 맞춰 줄인다.
3. durationMs를 `mm:ss` 형태로 변환한다.
4. safety 결과에 따라 공유 추천 여부와 설명 문구를 조정한다.

## 규칙

- AI는 영상 burn-in 자체를 수행하지 않고 메타데이터만 만든다.
- slot은 1부터 시작한다.
- 민감정보 검토가 필요하면 공유 문구를 보수적으로 생성한다.
- thumbnailTone은 질문과 quote의 키워드 기반으로 정한다.

## 검증 기준

- 네컷에 필요한 제목, 설명, clip 정보가 모두 있는지 확인한다.
- `reviewRequired=true`일 때 `shareRecommended=false`가 되는지 확인한다.
- durationLabel 형식이 일관적인지 확인한다.

