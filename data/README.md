# AI Data 폴더

이 폴더는 AI 기능 테스트용 mock 데이터와 로컬 입력 파일을 두는 공간이다.

## 주의

- 영상, 음성, transcript, 개인정보가 포함될 수 있는 파일은 저장소에 제공하지 않는다.
- `.gitignore`는 `data/*`를 기본 제외한다.
- 문서화용 안내 파일인 `README.md`와 필요 시 `.gitkeep`만 커밋 대상으로 허용한다.

## 예시

```text
data/
├── README.md
├── mock_data.mov      로컬 테스트용 영상, 커밋 제외
├── sample_audio.wav   로컬 테스트용 음성, 커밋 제외
└── transcript.json    로컬 테스트용 STT 결과, 커밋 제외
```
