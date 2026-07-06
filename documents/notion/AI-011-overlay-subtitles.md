# AI-011 질문/자막 영상 오버레이

## Notion 속성

| 속성 | 값 |
|---|---|
| Status | Implemented |
| Priority | P1 |
| Endpoint | `POST /api/v1/ai/overlay/subtitle`, `POST /api/v1/ai/overlay/subtitle-file` |
| Source | `source/overlay` |
| Skill | `skills/overlay` |
| Renderer | FFmpeg `drawtext` |
| STT Source | AI-002 local faster-whisper segment |

## 목적

답변 영상에 질문과 자막을 렌더링한다. 질문은 영상 상단에 계속 노출하고, 자막은 AI-002 STT의 timestamp segment를 기반으로 하단에 시간별로 노출한다.

## JSON Path 입력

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
  "transcript": "",
  "segments": [],
  "language": "ko",
  "speakerHint": "최기섭(아버지)",
  "runSttIfMissing": true,
  "providerMode": "auto",
  "segmentationMode": "namo-turn",
  "uploadToStorage": true,
  "storageProvider": "gcs",
  "storageBucket": "",
  "storagePrefix": "damso-ai/overlays",
  "storagePublicBaseUrl": ""
}
```

## Multipart 입력

```text
file=@data/mock_data_v2.mp4
answerId=ans_001
questionId=q_001
send_user=최대현
send_role=둘째 아들
question=자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?
receive_user=최기섭
receive_role=아버지
outputPath=tmp/AI-011-overlay-upload.mp4
language=ko
speakerHint=최기섭(아버지)
runSttIfMissing=true
providerMode=auto
segmentationMode=namo-turn
uploadToStorage=true
storageProvider=gcs
storageBucket=
storagePrefix=damso-ai/overlays
storagePublicBaseUrl=
```

## 성공 응답

```json
{
  "answerId": "ans_001",
  "questionId": "q_001",
  "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
  "interviewContext": {
    "send_user": "최대현",
    "send_role": "둘째 아들",
    "question": "자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?",
    "receive_user": "최기섭",
    "receive_role": "아버지"
  },
  "inputMediaPath": "/workspace/data/mock_data_v2.mp4",
  "outputMediaPath": "/workspace/tmp/AI-011-overlay-mock-data-v2.mp4",
  "outputMediaUrl": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
  "storageKey": "damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
  "storage": {
    "uploadRequested": true,
    "uploaded": true,
    "provider": "gcs",
    "bucket": "bucket",
    "objectName": "damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
    "storageUri": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4",
    "mediaUrl": "gs://bucket/damso-ai/overlays/2026/07/06/ans_001-q_001-abc123.mp4"
  },
  "transcript": "우리 아들 현수와 또 우리 딸 현지에게...",
  "sourceSegments": [
    {
      "startMs": 0,
      "endMs": 27200,
      "text": "우리 아들 현수와 또 우리 딸 현지에게..."
    }
  ],
  "captionSegments": [
    {
      "startMs": 0,
      "endMs": 3600,
      "text": "우리 아들 현수와 또"
    }
  ],
  "style": {
    "questionFont": "/workspace/source/assets/fonts/BMJUA/BMJUA_ttf.ttf",
    "subtitleFont": "/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf",
    "questionColor": "#F9F5E5",
    "subtitleColor": "#E4CD34",
    "questionPosition": "top_center_always_on",
    "subtitlePosition": "bottom_center_timed"
  },
  "warnings": [],
  "meta": {
    "team": "담소",
    "app": "살아있는 회고록",
    "renderer": "ffmpeg_drawtext",
    "sttProvider": "faster_whisper",
    "sttModel": "/workspace/source/models/faster-whisper-large-v3-turbo",
    "sourceSegmentCount": 2,
    "captionSegmentCount": 8,
    "videoWidth": 1920,
    "videoHeight": 1080,
    "durationSec": 40.0,
    "processingSec": 5.2
  }
}
```

## 처리 방식

1. 입력 영상 경로 또는 업로드 파일을 확인한다.
2. `segments`가 비어 있고 `runSttIfMissing=true`이면 AI-002 STT를 실행한다.
3. AI-002 기본값은 local faster-whisper 1순위이므로 자막용 timestamp segment를 생성한다.
4. 긴 whisper segment를 읽기 가능한 caption segment로 나누고, 원 segment 시간 안에서 비례 배분한다.
5. 질문은 영상 전체 구간 상단 중앙에 계속 overlay한다.
6. 자막은 caption segment 시간에 맞춰 하단 중앙에 overlay한다.
7. FFmpeg `drawtext`로 mp4 결과물을 생성하고 `outputMediaPath`를 반환한다.
8. `uploadToStorage=true`이면 Object Storage 업로드를 시도하고 `outputMediaUrl`, `storageKey`, `storage`를 반환한다.

## Object Storage Upload

| Field | 설명 |
|---|---|
| `uploadToStorage` | `true`이면 렌더링된 mp4 업로드를 시도 |
| `storageProvider` | `gcs` 또는 개발용 `local` |
| `storageBucket` | GCS bucket. 비워두면 `DAMSO_GCS_BUCKET` 사용 |
| `storagePrefix` | Object key prefix. 기본 `damso-ai/overlays` |
| `storageObjectName` | 직접 object key를 지정하고 싶을 때 사용 |
| `storagePublicBaseUrl` | CDN/public URL base. 비워두면 `gs://bucket/object` 반환 |
| `requireStorageUpload` | 업로드 필수 여부 표시용. 기본 `false` |

GCP Storage bucket과 service account는 추후 준비 후 `.env`의 `DAMSO_GCS_BUCKET`, `GOOGLE_APPLICATION_CREDENTIALS`, `DAMSO_GCS_PUBLIC_BASE_URL`에 채운다. 설정이 없으면 영상 생성은 성공하고 `storage.uploaded=false`, `storage.skippedReason`이 반환된다.

## Segmentation Mode

| Mode | 설명 | 주의 |
|---|---|---|
| `none` | whisper segment를 길이 기준으로 caption segment로 나눈다. | fallback 안정 모드 |
| `pyannote` | `pyannote/segmentation-3.0` VAD speech region과 whisper transcript를 결합한다. | HF token과 모델 조건 동의 필요 |
| `namo-turn` | `videosdk-live/Namo-Turn-Detector-v1-Multilingual`로 텍스트 turn boundary를 판단한다. | 기본 모드, ONNX 모델 다운로드 필요 |

`namo-turn` mode에서 `segments`가 비어 있으면 whisper STT와 Namo 모델 prewarm을 병렬로 시작한다. Namo는 transcript 텍스트가 필요하므로 최종 turn boundary 판단은 STT 이후 수행한다.

## 스타일 규칙

- 질문 폰트: `BMJUA`
- 질문 색상: `#F9F5E5`
- 질문 효과: 검은색 반투명 배경, 검은색 그림자/외곽선
- 자막 폰트: `NanumSquareRound Bold` 우선, 없으면 `Noto Sans CJK KR Bold`, 없으면 `BMJUA`
- 자막 색상: `#E4CD34`
- 자막 효과: 짙은 갈색/검은색 그림자/외곽선, 배경 없음

## 실패 응답

```json
{
  "warnings": ["overlay_failed", "ffmpeg render failed: ..."],
  "meta": {
    "renderer": "ffmpeg_drawtext",
    "usedFallback": true,
    "fallbackReason": "..."
  }
}
```
