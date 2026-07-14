# AI Server 폴더

이 폴더는 AI 기능을 배포하거나 실행할 때 필요한 설치 파일, 세팅 스크립트, 운영 보조 파일을 두는 공간이다.

## 역할

- 로컬/서버 환경 세팅용 `.sh` 스크립트 관리
- 패키지 설치, 모델 실행 준비, ffmpeg 확인 등 배포 전 작업 정리
- 운영 시 필요한 환경 변수 예시와 실행 순서 문서화

## 현재 파일

```text
server/
├── README.md
├── Dockerfile        PyTorch CUDA 기반 AI 실행 이미지
├── requirements.txt  Python 패키지 목록
├── 0_redis_run.sh    Redis queue 컨테이너 실행 스크립트
├── 1_Download.sh     모델/데이터 다운로드 준비용 스크립트
├── 2_env_build.sh    Docker 이미지 빌드 스크립트
├── 3_env_run.sh      Docker 컨테이너 실행 스크립트
├── 4_api_run.sh      컨테이너 내부 API 서버 실행 스크립트
├── 5_worker_run.sh   컨테이너 내부 별도 worker 실행 스크립트
├── 6_endpoint_check.sh Tailscale endpoint 확인 스크립트
├── 7_funnel_start.sh Tailscale Funnel 공개 HTTPS endpoint 시작
├── 8_funnel_stop.sh  Tailscale Funnel 중지
├── 9_funnel_status.sh Tailscale Funnel 상태 확인
├── 10_api_run_prod.sh 운영용 API only 실행
├── 11_worker_run_prod.sh 운영용 worker only 실행
├── 12_health_watchdog.sh API/Redis/Funnel health 점검 및 단기 자동 복구
└── RUNBOOK.md 운영 장애 대응 문서
```

## 실행 기준

- Docker 이미지는 현재 서버에 있는 `kor_med_qa_benchmark:latest` 이름을 그대로 사용한다.
- 컨테이너 이름은 `damso-ai`를 사용한다.
- 프로젝트 루트 `/home/medisc/eiden/DAMSO-APP/ai`를 컨테이너의 `/workspace`에 마운트한다.
- API endpoint 실행을 위해 `8000:8000` 포트를 매핑한다.
- `/home/medisc/eiden/DAMSO-APP/ai/.env`를 `--env-file`로 주입한다.
- Redis queue는 `damso-redis` 컨테이너와 `damso-ai-net` 네트워크를 사용한다.
- Redis는 Docker 내부 네트워크에서만 사용하며 host/Tailscale에 노출하지 않는다.
- host/Tailscale에 노출되는 포트는 AI API의 `8000` 하나다.
- 영상 처리를 위해 Dockerfile에서 `ffmpeg`를 설치한다.
- Python 패키지는 `requirements.txt` 기준으로 설치한다.
- STT 기본 경로는 자막 segment 생성을 위해 local faster-whisper GPU 실행을 우선한다.

## 기본 실행 순서

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
bash 0_redis_run.sh
bash 2_env_build.sh
bash 3_env_run.sh
```

컨테이너 접속:

```bash
docker exec -it damso-ai bash
cd /workspace
```

API 서버 실행:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/4_api_run.sh
```

API 서버와 worker를 분리하려면 API 서버는 내장 worker를 끄고 실행한다.

```bash
export DAMSO_AI_START_EMBEDDED_WORKER=false
bash server/4_api_run.sh
```

별도 worker 실행:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/5_worker_run.sh
```

운영 기준 분리 실행:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/10_api_run_prod.sh
```

다른 터미널 또는 별도 container/process에서 worker 실행:

```bash
docker exec -it damso-ai bash
cd /workspace
bash server/11_worker_run_prod.sh
```

운영 장애 대응은 [RUNBOOK.md](/home/medisc/eiden/DAMSO-APP/ai/server/RUNBOOK.md)를 기준으로 한다.

운영 health 단기 자동 복구:

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
bash 12_health_watchdog.sh --once
```

반복 감시:

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
DAMSO_WATCHDOG_INTERVAL_SEC=30 bash 12_health_watchdog.sh --loop
```

`12_health_watchdog.sh`는 `damso-redis`, `damso-ai`, 컨테이너 내부 API 프로세스, 로컬 health, Tailscale Funnel public health를 순서대로 확인한다. 로컬 API가 살아 있는데 public HTTPS만 실패하면 `tailscaled`와 Funnel 설정을 재적용한다.

Tailscale endpoint 확인:

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
bash 6_endpoint_check.sh
```

현재 AI 서버 Tailscale endpoint 형식:

```text
http://<tailscale-ip>:8000
```

현재 서버에서 확인된 Tailscale IP가 `100.118.179.90`이면 앱서버는 아래 endpoint를 호출한다.

```text
GET  http://100.118.179.90:8000/api/v1/ai/health
POST http://100.118.179.90:8000/api/v1/ai/jobs
GET  http://100.118.179.90:8000/api/v1/ai/jobs/{job_id}
```

## Tailscale Funnel 공개 endpoint

Tailscale `100.x.x.x` 주소는 tailnet 내부 전용이다. 외부 앱서버가 tailnet에 들어오지 않고 AI API를 호출해야 하면 Tailscale Funnel을 사용한다.

주의:

- Funnel은 tailnet 내부 전용이 아니라 공개 HTTPS URL을 만든다.
- URL 형식은 `https://<host>.<tailnet>.ts.net`이다.
- 호스트의 `127.0.0.1:8000`으로 프록시되므로, 컨테이너는 계속 `-p 8000:8000`으로 실행하면 된다.
- Funnel이 허용하는 HTTPS listen port는 Tailscale 정책상 `443`, `8443`, `10000` 중 하나다.
- 비-health API는 `.env`의 `DAMSO_AI_API_KEY` 또는 기존 `gateway_auth_token`이 있으면 아래 헤더 중 하나가 필요하다.

```text
Authorization: Bearer <token>
X-Damso-AI-Key: <token>
```

Funnel 시작:

```bash
cd /home/medisc/eiden/DAMSO-APP/ai/server
bash 7_funnel_start.sh
```

Funnel 상태 확인:

```bash
bash 9_funnel_status.sh
```

Funnel 중지:

```bash
bash 8_funnel_stop.sh
```

현재 서버의 DNS name이 `eiden-main-gpu.tailf7cde3.ts.net`이면 공개 endpoint는 아래 형식이다.

```text
GET  https://eiden-main-gpu.tailf7cde3.ts.net/api/v1/ai/health
POST https://eiden-main-gpu.tailf7cde3.ts.net/api/v1/ai/jobs
GET  https://eiden-main-gpu.tailf7cde3.ts.net/api/v1/ai/jobs/{job_id}
```

표준 운영 경로는 trailing slash 없는 형태다. 다만 백엔드 retry 또는 HTTP client 설정으로 `/api/v1/ai/jobs/`, `/api/v1/ai/jobs/{job_id}/`, `/api/v1/ai/jobs/{job_id}/cancel/`가 들어와도 FastAPI redirect 없이 같은 endpoint에서 처리한다.

## mediaUrl 네트워크 조건

앱서버가 `POST /api/v1/ai/jobs`에 `mediaUrl`을 넣는 경우, 그 URL은 `damso-ai` 컨테이너 내부에서 직접 접근 가능해야 한다.

권장:

- GCS 같은 public 또는 VPC-accessible signed URL
- 서비스 계정 credential을 AI 서버에 둘 수 있는 내부 배치에서는 `gs://bucket/object`도 사용할 수 있다.
- AI 컨테이너가 접근 가능한 사설망 URL

주의:

- host의 Tailscale IP를 다시 `mediaUrl`로 넣는 hairpin 구조는 Docker bridge 네트워크에서 timeout이 날 수 있다.
- 앱서버가 Tailscale-only URL을 넘길 계획이면 AI 컨테이너도 해당 Tailscale 대역에 outbound 접근 가능하도록 별도 네트워크 설정이 필요하다.
- 직접 영상 업로드 방식은 `POST /api/v1/ai/stt/transcribe-file`로 가능하다.

Redis queue 환경 변수:

```bash
DAMSO_AI_QUEUE_BACKEND=redis
DAMSO_REDIS_URL=redis://damso-redis:6379/0
DAMSO_REDIS_PREFIX=damso:ai
DAMSO_AI_START_EMBEDDED_WORKER=false
DAMSO_AI_JOB_TIMEOUT_SEC=900
```

STT/worker 기본 환경 변수:

```bash
DAMSO_STT_MODEL=/workspace/source/models/faster-whisper-large-v3-turbo
DAMSO_STT_DEVICE=cuda
DAMSO_STT_COMPUTE_TYPE=float16
DAMSO_WHISPER_NUM_WORKERS=8
DAMSO_AI_WORKER_CONCURRENCY=2
```

운영 보안/리소스 제한 환경 변수:

```bash
DAMSO_ALLOW_FILE_MEDIA_URL=false
DAMSO_MEDIA_URL_ALLOWED_HOSTS=storage.googleapis.com
DAMSO_MEDIA_ALLOWED_CONTENT_TYPES=video/mp4,video/quicktime,video/x-m4v,application/octet-stream
DAMSO_MEDIA_DOWNLOAD_MAX_BYTES=0
DAMSO_MEDIA_FILE_MAX_BYTES=0
DAMSO_MEDIA_MAX_DURATION_SEC=0
DAMSO_EDITED_VIDEO_UPLOAD_ALLOWED_HOSTS=storage.googleapis.com
```

`DAMSO_MEDIA_URL_ALLOWED_HOSTS`와 `DAMSO_EDITED_VIDEO_UPLOAD_ALLOWED_HOSTS`는 쉼표로 구분한다. GCS signed URL은 보통 `storage.googleapis.com`을 사용한다.

`providerMode=auto`는 local faster-whisper를 먼저 사용하고, 실패하면 OpenRouter STT `microsoft/mai-transcribe-1.5`로 fallback한다. OpenRouter STT는 현재 연동상 전체 transcript 중심이므로 자막 오버레이에는 local faster-whisper의 `segments[].startMs`, `segments[].endMs`를 사용한다.

AI-011 결과 영상 GCS 업로드 환경 변수:

```bash
DAMSO_STORAGE_PROVIDER=gcs
DAMSO_GCS_BUCKET=
DAMSO_GCS_PREFIX=damso-ai/overlays
DAMSO_GCS_PUBLIC_BASE_URL=
GOOGLE_APPLICATION_CREDENTIALS=
```

`DAMSO_GCS_BUCKET`과 `GOOGLE_APPLICATION_CREDENTIALS`는 GCP Storage bucket과 service account가 준비된 뒤 채운다. `DAMSO_GCS_PUBLIC_BASE_URL`을 비우면 업로드 성공 시 `outputMediaUrl`은 `gs://bucket/object` 형식으로 반환된다. CDN/public URL을 쓰려면 나중에 base URL을 채운다.

## 작성 규칙

- 실행 스크립트는 `.sh`로 작성한다.
- 비밀키는 스크립트에 직접 쓰지 않고 환경 변수로 받는다.
- mock 데이터는 `data/`에서 로컬로만 참조한다.
- `/backend`, `/frontend` 설치나 배포는 이 폴더의 범위가 아니다.
