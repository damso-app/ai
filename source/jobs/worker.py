from __future__ import annotations

import copy
import json
import os
import queue
import subprocess
import tempfile
import threading
import time
import uuid
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from source.fallback import FallbackRequest, build_fallback_result
from source.jobs.schema import AiJobRequest
from source.pipeline import build_answer_pipeline_results
from source.status import ProcessingStatusRequest, calculate_processing_status
from source.stt import SttRequest, transcribe_media

JobStatus = str

_QUEUE: queue.Queue[str] = queue.Queue()
_JOBS: dict[str, dict[str, Any]] = {}
_REQUESTS: dict[str, AiJobRequest] = {}
_LOCK = threading.RLock()
_STOP_EVENT = threading.Event()
_WORKERS: list[threading.Thread] = []
_REDIS_CLIENT: Any | None = None


def enqueue_ai_job(request: AiJobRequest) -> dict[str, Any]:
    start_job_workers()

    job_id = request.job_id or _generate_job_id(request)
    request = replace(request, job_id=job_id)
    now = _now_iso()
    estimated_total_seconds = _estimate_total_seconds(request)
    snapshot = {
        "jobId": job_id,
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "status": "queued",
        "progress": 0,
        "currentStepLabel": "AI 작업 대기 중",
        "queuePosition": _current_queue_size() + 1,
        "pollUrl": f"/api/v1/ai/jobs/{job_id}",
        "timingPollUrl": f"/api/v1/ai/jobs/{job_id}?includeResult=false",
        "callbackRegistered": bool(request.callback_url),
        "callbackUrlRegistered": bool(request.callback_url),
        "resultDelivery": "callback+polling-fallback" if request.callback_url else "polling",
        "mediaSourceType": _media_source_type(request),
        "mediaDurationSeconds": request.media_duration_seconds,
        "estimatedProcessingSeconds": request.estimated_processing_seconds,
        "estimatedTotalSeconds": estimated_total_seconds,
        "estimatedRemainingSeconds": estimated_total_seconds,
        "elapsedSeconds": 0,
        "processingElapsedSeconds": 0,
        "timing": {
            "queuedAt": now,
            "startedAt": None,
            "completedAt": None,
            "elapsedSeconds": 0,
            "processingElapsedSeconds": 0,
            "estimatedTotalSeconds": estimated_total_seconds,
            "estimatedRemainingSeconds": estimated_total_seconds,
        },
        "interviewContext": request.interview_context,
        "result": None,
        "error": None,
        "createdAt": now,
        "queuedAt": now,
        "startedAt": None,
        "completedAt": None,
        "updatedAt": now,
    }

    if _use_redis():
        return _enqueue_ai_job_redis(job_id, request, snapshot)

    with _LOCK:
        if job_id in _JOBS:
            return copy.deepcopy(_JOBS[job_id])
        _JOBS[job_id] = snapshot
        _REQUESTS[job_id] = request
        _QUEUE.put(job_id)

    return copy.deepcopy(snapshot)


def get_ai_job(job_id: str) -> dict[str, Any] | None:
    if _use_redis():
        snapshot = _get_ai_job_redis(job_id)
        return _with_dynamic_timing(snapshot) if snapshot is not None else None

    with _LOCK:
        snapshot = _JOBS.get(job_id)
        if snapshot is None:
            return None
        return _with_dynamic_timing(copy.deepcopy(snapshot))


def start_job_workers() -> None:
    with _LOCK:
        if _WORKERS:
            return
        _STOP_EVENT.clear()
        concurrency = max(1, int(os.getenv("DAMSO_AI_WORKER_CONCURRENCY", "1")))
        for worker_index in range(concurrency):
            thread = threading.Thread(
                target=_worker_loop,
                name=f"damso-ai-worker-{worker_index + 1}",
                daemon=True,
            )
            thread.start()
            _WORKERS.append(thread)


def stop_job_workers(timeout_sec: float = 3.0) -> None:
    _STOP_EVENT.set()
    with _LOCK:
        workers = list(_WORKERS)
        _WORKERS.clear()
    for thread in workers:
        thread.join(timeout=timeout_sec)


def _worker_loop() -> None:
    if _use_redis():
        _redis_worker_loop()
        return

    while not _STOP_EVENT.is_set():
        try:
            job_id = _QUEUE.get(timeout=0.2)
        except queue.Empty:
            continue
        try:
            request = _REQUESTS[job_id]
            _run_job(job_id, request)
        finally:
            _QUEUE.task_done()


def _redis_worker_loop() -> None:
    while not _STOP_EVENT.is_set():
        try:
            client = _redis_client()
            item = client.blpop(_redis_queue_key(), timeout=1)
            if not item:
                continue
            _, raw_job_id = item
        except Exception:
            _reset_redis_client()
            time.sleep(1)
            continue
        job_id = str(raw_job_id)
        request = _get_ai_job_request_redis(job_id)
        if request is None:
            continue
        _run_job(job_id, request)


def _run_job(job_id: str, request: AiJobRequest) -> None:
    started_at = time.perf_counter()
    started_at_iso = _now_iso()
    temp_media_path: Path | None = None

    try:
        _update_job(
            job_id,
            status="processing",
            progress=10,
            currentStepLabel="영상 입력 준비 중",
            queuePosition=0,
            startedAt=started_at_iso,
        )
        media_path, temp_media_path = _prepare_media_input(request)
        media_duration_seconds = request.media_duration_seconds or _probe_media_duration_seconds(media_path)
        if media_duration_seconds:
            _update_job(
                job_id,
                mediaDurationSeconds=round(media_duration_seconds, 3),
                estimatedTotalSeconds=_estimate_total_seconds(
                    replace(request, media_duration_seconds=media_duration_seconds)
                ),
            )

        stt_request = SttRequest(
            answer_id=request.answer_id,
            question_id=request.question_id,
            question=request.question,
            send_user=request.send_user,
            send_role=request.send_role,
            receive_user=request.receive_user,
            receive_role=request.receive_role,
            media_path=media_path,
            language=request.language,
            speaker_hint=request.speaker_hint or f"{request.receive_user}({request.receive_role})",
        )

        _update_job(
            job_id,
            progress=35,
            currentStepLabel="AI-002 STT 처리 중",
        )
        result = transcribe_media(
            stt_request,
            use_mock=request.use_mock,
            provider_mode=request.provider_mode,  # type: ignore[arg-type]
            model_name=request.model_name,
            openrouter_model=request.openrouter_model,
            device=request.device,
            compute_type=request.compute_type,
            beam_size=request.beam_size,
            vad_filter=request.vad_filter,
        )

        if request.include_downstream:
            _update_job(
                job_id,
                progress=70,
                currentStepLabel="AI-003~AI-009 후속 처리 중",
            )
            result["pipelineResults"] = build_answer_pipeline_results(
                stt_result=result,
                request=stt_request,
                job_id=job_id,
                family_label=request.family_label,
                share_target=request.share_target,
            )

        failed = _is_failed_result(result)
        status = "failed" if failed else "completed"
        label = "AI 처리 실패" if failed else "AI 처리 완료"
        result.setdefault("meta", {})["jobProcessingSec"] = round(time.perf_counter() - started_at, 2)
        result.setdefault("meta", {})["jobMode"] = _job_mode_label()

        _update_job(
            job_id,
            status=status,
            progress=100 if not failed else None,
            currentStepLabel=label,
            result=result,
            error=_failure_reason(result) if failed else None,
            completedAt=_now_iso(),
            estimatedRemainingSeconds=0,
        )
    except Exception as exc:
        failed_result = _build_job_failure_result(job_id, request, exc)
        _update_job(
            job_id,
            status="failed",
            progress=None,
            currentStepLabel="AI 처리 실패",
            result=failed_result,
            error=f"{type(exc).__name__}: {str(exc)[:200]}",
            completedAt=_now_iso(),
            estimatedRemainingSeconds=0,
        )
    finally:
        if temp_media_path is not None:
            temp_media_path.unlink(missing_ok=True)

    _deliver_callback(job_id, request)


def _prepare_media_input(request: AiJobRequest) -> tuple[str, Path | None]:
    if request.use_mock:
        return request.media_path or request.media_url or request.media_storage_key or "", None

    if request.media_url:
        return _download_media_url(request.media_url)

    if request.media_path:
        return request.media_path, None

    if request.media_storage_key:
        raise RuntimeError(
            "mediaStorageKey requires an app-server signed URL or a project-specific storage adapter."
        )

    raise RuntimeError("mediaPath, mediaUrl, or mediaStorageKey is required.")


def _download_media_url(media_url: str) -> tuple[str, Path]:
    parsed = urlparse(media_url)
    if parsed.scheme in {"http", "https"}:
        suffix = Path(parsed.path).suffix or ".bin"
        with tempfile.NamedTemporaryFile(prefix="damso_ai_job_", suffix=suffix, delete=False) as fp:
            temp_path = Path(fp.name)
            try:
                timeout = float(os.getenv("DAMSO_MEDIA_DOWNLOAD_TIMEOUT_SEC", "30"))
                max_bytes = int(os.getenv("DAMSO_MEDIA_DOWNLOAD_MAX_BYTES", "0") or "0")
                downloaded = 0
                request = Request(media_url, headers={"User-Agent": "damso-ai/1.0"})
                with urlopen(request, timeout=timeout) as response:
                    while True:
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if max_bytes > 0 and downloaded > max_bytes:
                            raise RuntimeError("mediaUrl download exceeded DAMSO_MEDIA_DOWNLOAD_MAX_BYTES.")
                        fp.write(chunk)
            except Exception:
                temp_path.unlink(missing_ok=True)
                raise
        return str(temp_path), temp_path

    if parsed.scheme == "file":
        return parsed.path, None

    if parsed.scheme == "s3":
        return _download_s3_url(media_url)

    raise RuntimeError(f"Unsupported mediaUrl scheme: {parsed.scheme or 'empty'}")


def _download_s3_url(media_url: str) -> tuple[str, Path]:
    try:
        import boto3  # type: ignore[import-not-found]
    except Exception as exc:
        raise RuntimeError("s3:// mediaUrl requires boto3 and object storage credentials.") from exc

    parsed = urlparse(media_url)
    bucket = parsed.netloc
    key = parsed.path.lstrip("/")
    if not bucket or not key:
        raise RuntimeError("s3:// mediaUrl must include bucket and key.")

    suffix = Path(key).suffix or ".bin"
    with tempfile.NamedTemporaryFile(prefix="damso_ai_job_s3_", suffix=suffix, delete=False) as fp:
        temp_path = Path(fp.name)

    client = boto3.client("s3", endpoint_url=os.getenv("DAMSO_S3_ENDPOINT_URL") or None)
    client.download_file(bucket, key, str(temp_path))
    return str(temp_path), temp_path


def _deliver_callback(job_id: str, request: AiJobRequest) -> None:
    if not request.callback_url:
        return

    snapshot = get_ai_job(job_id)
    if snapshot is None:
        return

    headers = {"Content-Type": "application/json"}
    if request.callback_token:
        headers["Authorization"] = f"Bearer {request.callback_token}"

    body = json.dumps(snapshot, ensure_ascii=False).encode("utf-8")
    timeout = float(os.getenv("DAMSO_CALLBACK_TIMEOUT_SEC", "10"))
    max_attempts = max(1, int(os.getenv("DAMSO_CALLBACK_RETRY_COUNT", "3")))
    backoff_sec = max(0.0, float(os.getenv("DAMSO_CALLBACK_RETRY_BACKOFF_SEC", "1")))
    last_delivery: dict[str, Any] = {}

    for attempt in range(1, max_attempts + 1):
        http_request = Request(request.callback_url, data=body, headers=headers, method="POST")
        try:
            with urlopen(http_request, timeout=timeout) as response:
                callback_status = int(response.status)
            delivered = 200 <= callback_status < 300
            last_delivery = {
                "delivered": delivered,
                "statusCode": callback_status,
                "attempts": attempt,
                "deliveredAt": _now_iso(),
            }
            if delivered:
                _update_job(job_id, callbackDelivery=last_delivery)
                return
        except Exception as exc:
            last_delivery = {
                "delivered": False,
                "error": f"{type(exc).__name__}: {str(exc)[:160]}",
                "attempts": attempt,
                "deliveredAt": _now_iso(),
            }
        if attempt < max_attempts and backoff_sec > 0:
            time.sleep(backoff_sec * attempt)

    _update_job(job_id, callbackDelivery=last_delivery)


def _update_job(job_id: str, **updates: Any) -> None:
    if _use_redis():
        _update_job_redis(job_id, **updates)
        return

    with _LOCK:
        snapshot = _JOBS.get(job_id)
        if snapshot is None:
            return
        updates = _merge_timing_updates(snapshot, updates)
        snapshot.update(updates)
        snapshot["updatedAt"] = _now_iso()


def _is_failed_result(result: dict[str, Any]) -> bool:
    warnings = result.get("warnings", [])
    if isinstance(warnings, list) and "stt_failed" in warnings:
        return True
    pipeline = result.get("pipelineResults", {})
    return isinstance(pipeline, dict) and "AI-010" in pipeline


def _failure_reason(result: dict[str, Any]) -> str | None:
    warnings = result.get("warnings", [])
    if isinstance(warnings, list) and warnings:
        return ", ".join(str(item) for item in warnings[:3])
    pipeline = result.get("pipelineResults", {})
    if isinstance(pipeline, dict):
        fallback = pipeline.get("AI-010", {})
        if isinstance(fallback, dict):
            return str(fallback.get("fallbackReason") or fallback.get("failedStep") or "pipeline_failed")
    return None


def _build_job_failure_result(job_id: str, request: AiJobRequest, exc: Exception) -> dict[str, Any]:
    status = calculate_processing_status(
        ProcessingStatusRequest(
            job_id=job_id,
            question=request.question,
            send_user=request.send_user,
            send_role=request.send_role,
            receive_user=request.receive_user,
            receive_role=request.receive_role,
            failed_step="job_worker",
        )
    )
    fallback = build_fallback_result(
        FallbackRequest(
            job_id=job_id,
            failed_step="job_worker",
            question=request.question,
            send_user=request.send_user,
            send_role=request.send_role,
            receive_user=request.receive_user,
            receive_role=request.receive_role,
            has_transcript=False,
        )
    )
    fallback["fallbackReason"] = f"{type(exc).__name__}: {str(exc)[:180]}"
    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": request.interview_context,
        "transcript": "",
        "segments": [],
        "warnings": ["job_worker_failed"],
        "pipelineResults": {
            "AI-008": status,
            "AI-010": fallback,
        },
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "jobMode": _job_mode_label(),
            "usedFallback": True,
        },
    }


def _generate_job_id(request: AiJobRequest) -> str:
    answer_part = request.answer_id.strip() or "answer"
    return f"ai_job_{answer_part}_{uuid.uuid4().hex[:10]}"


def _enqueue_ai_job_redis(job_id: str, request: AiJobRequest, snapshot: dict[str, Any]) -> dict[str, Any]:
    client = _redis_client()
    job_key = _redis_job_key(job_id)
    if client.exists(job_key):
        existing = _get_ai_job_redis(job_id)
        if existing is not None:
            return existing

    client.set(_redis_request_key(job_id), _json_dumps(asdict(request)))
    client.set(job_key, _json_dumps(snapshot))
    client.rpush(_redis_queue_key(), job_id)
    return copy.deepcopy(snapshot)


def _get_ai_job_redis(job_id: str) -> dict[str, Any] | None:
    raw_value = _redis_client().get(_redis_job_key(job_id))
    if raw_value is None:
        return None
    return _json_loads(raw_value)


def _get_ai_job_request_redis(job_id: str) -> AiJobRequest | None:
    raw_value = _redis_client().get(_redis_request_key(job_id))
    if raw_value is None:
        return None
    data = _json_loads(raw_value)
    if not isinstance(data, dict):
        return None
    return AiJobRequest(**data)


def _update_job_redis(job_id: str, **updates: Any) -> None:
    client = _redis_client()
    job_key = _redis_job_key(job_id)
    raw_value = client.get(job_key)
    if raw_value is None:
        return
    snapshot = _json_loads(raw_value)
    if not isinstance(snapshot, dict):
        return
    updates = _merge_timing_updates(snapshot, updates)
    snapshot.update(updates)
    snapshot["updatedAt"] = _now_iso()
    client.set(job_key, _json_dumps(snapshot))


def _merge_timing_updates(snapshot: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    if not updates:
        return updates
    updated = dict(updates)
    timing_updates: dict[str, Any] = {}
    for top_key, timing_key in (
        ("queuedAt", "queuedAt"),
        ("startedAt", "startedAt"),
        ("completedAt", "completedAt"),
        ("estimatedTotalSeconds", "estimatedTotalSeconds"),
        ("estimatedRemainingSeconds", "estimatedRemainingSeconds"),
    ):
        if top_key in updated:
            timing_updates[timing_key] = updated[top_key]
    if timing_updates:
        existing_timing = updated.get("timing") or snapshot.get("timing")
        timing = dict(existing_timing) if isinstance(existing_timing, dict) else {}
        timing.update(timing_updates)
        updated["timing"] = timing
    return updated


def _with_dynamic_timing(snapshot: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(snapshot)
    now = datetime.now(timezone.utc)
    created_at = _parse_iso(result.get("createdAt") or result.get("queuedAt")) or now
    started_at = _parse_iso(result.get("startedAt"))
    completed_at = _parse_iso(result.get("completedAt"))
    terminal_at = completed_at or now
    elapsed_seconds = max(0.0, (terminal_at - created_at).total_seconds())
    processing_elapsed_seconds = (
        max(0.0, (terminal_at - started_at).total_seconds()) if started_at else 0.0
    )
    estimated_total_seconds = _coerce_float(result.get("estimatedTotalSeconds"))
    if estimated_total_seconds is None:
        estimated_total_seconds = _estimate_total_seconds_from_snapshot(result)
    status = str(result.get("status") or "")
    estimated_remaining_seconds = (
        0.0
        if status in {"completed", "failed"}
        else max(0.0, estimated_total_seconds - elapsed_seconds)
    )

    result["elapsedSeconds"] = round(elapsed_seconds, 2)
    result["processingElapsedSeconds"] = round(processing_elapsed_seconds, 2)
    result["estimatedTotalSeconds"] = round(estimated_total_seconds, 2)
    result["estimatedRemainingSeconds"] = round(estimated_remaining_seconds, 2)
    timing = dict(result.get("timing") or {})
    timing.update(
        {
            "queuedAt": result.get("queuedAt") or result.get("createdAt"),
            "startedAt": result.get("startedAt"),
            "completedAt": result.get("completedAt"),
            "elapsedSeconds": result["elapsedSeconds"],
            "processingElapsedSeconds": result["processingElapsedSeconds"],
            "estimatedTotalSeconds": result["estimatedTotalSeconds"],
            "estimatedRemainingSeconds": result["estimatedRemainingSeconds"],
        }
    )
    result["timing"] = timing
    return result


def _estimate_total_seconds(request: AiJobRequest) -> float:
    explicit = _coerce_float(request.estimated_processing_seconds)
    if explicit is not None and explicit > 0:
        return round(explicit, 2)
    duration = _coerce_float(request.media_duration_seconds) or 0.0
    base = _env_float("DAMSO_AI_ESTIMATE_BASE_SEC", 20.0)
    factor = _env_float("DAMSO_AI_ESTIMATE_PER_MEDIA_SEC", 0.35)
    minimum = _env_float("DAMSO_AI_ESTIMATE_MIN_SEC", 15.0)
    maximum = _env_float("DAMSO_AI_ESTIMATE_MAX_SEC", 900.0)
    estimate = max(minimum, base + duration * factor)
    return round(min(maximum, estimate), 2)


def _estimate_total_seconds_from_snapshot(snapshot: dict[str, Any]) -> float:
    explicit = _coerce_float(snapshot.get("estimatedProcessingSeconds"))
    if explicit is not None and explicit > 0:
        return explicit
    duration = _coerce_float(snapshot.get("mediaDurationSeconds")) or 0.0
    base = _env_float("DAMSO_AI_ESTIMATE_BASE_SEC", 20.0)
    factor = _env_float("DAMSO_AI_ESTIMATE_PER_MEDIA_SEC", 0.35)
    minimum = _env_float("DAMSO_AI_ESTIMATE_MIN_SEC", 15.0)
    maximum = _env_float("DAMSO_AI_ESTIMATE_MAX_SEC", 900.0)
    return min(maximum, max(minimum, base + duration * factor))


def _probe_media_duration_seconds(media_path: str) -> float | None:
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        duration = _coerce_float(result.stdout.strip())
        return duration if duration and duration > 0 else None
    except Exception:
        return None


def _media_source_type(request: AiJobRequest) -> str:
    if request.media_url:
        return "mediaUrl"
    if request.media_storage_key:
        return "mediaStorageKey"
    if request.media_path:
        return "mediaPath"
    return "none"


def _parse_iso(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        return None


def _coerce_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _queue_backend() -> str:
    default_backend = "redis" if os.getenv("DAMSO_REDIS_URL") else "memory"
    return os.getenv("DAMSO_AI_QUEUE_BACKEND", default_backend).strip().lower()


def _use_redis() -> bool:
    return _queue_backend() == "redis"


def _job_mode_label() -> str:
    return "redis_queue" if _use_redis() else "internal_queue"


def _current_queue_size() -> int:
    if _use_redis():
        return int(_redis_client().llen(_redis_queue_key()))
    return _QUEUE.qsize()


def _redis_client() -> Any:
    global _REDIS_CLIENT
    if _REDIS_CLIENT is not None:
        return _REDIS_CLIENT

    try:
        import redis
    except Exception as exc:
        raise RuntimeError("Redis queue backend requires the 'redis' Python package.") from exc

    redis_url = os.getenv("DAMSO_REDIS_URL", "redis://localhost:6379/0")
    _REDIS_CLIENT = redis.Redis.from_url(redis_url, decode_responses=True)
    _REDIS_CLIENT.ping()
    return _REDIS_CLIENT


def _reset_redis_client() -> None:
    global _REDIS_CLIENT
    _REDIS_CLIENT = None


def _redis_prefix() -> str:
    return os.getenv("DAMSO_REDIS_PREFIX", "damso:ai").strip(":")


def _redis_queue_key() -> str:
    return f"{_redis_prefix()}:jobs:queue"


def _redis_job_key(job_id: str) -> str:
    return f"{_redis_prefix()}:jobs:{job_id}"


def _redis_request_key(job_id: str) -> str:
    return f"{_redis_prefix()}:jobs:{job_id}:request"


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _json_loads(value: str | bytes) -> Any:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return json.loads(value)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
