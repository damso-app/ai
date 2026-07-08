# GCS Storage

AI가 생성한 결과 파일을 GCS로 보내는 공통 모듈이다. 개발 중에는 `local` provider로 파일 복사 mock을 사용할 수 있다.

## 지원 provider

- `gcs`: Google Cloud Storage 업로드
- `local`: 개발 검증용 로컬 디렉터리 복사

## GCS 환경 변수

```bash
DAMSO_STORAGE_PROVIDER=gcs
DAMSO_GCS_BUCKET=
DAMSO_GCS_PREFIX=damso-ai/overlays
DAMSO_GCS_PUBLIC_BASE_URL=
GOOGLE_APPLICATION_CREDENTIALS=/workspace/secrets/gcp-service-account.json
```

`DAMSO_GCS_PUBLIC_BASE_URL`을 비워두면 응답의 `outputMediaUrl`은 `gs://bucket/object` 형식으로 내려간다. CDN 또는 public bucket URL을 쓰려면 나중에 이 값을 채운다.

## 개발용 local 환경 변수

```bash
DAMSO_STORAGE_PROVIDER=local
DAMSO_LOCAL_STORAGE_DIR=/workspace/tmp/object-storage
DAMSO_LOCAL_STORAGE_PUBLIC_BASE_URL=
```

`local` provider는 실제 운영용이 아니라 업로드 훅 검증용이다.
