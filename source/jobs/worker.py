from __future__ import annotations

import copy
import json
import os
import queue
import shutil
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
from source.overlay import OverlayRenderRequest, OverlaySegment, render_question_subtitle_overlay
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


class JobCanceledError(RuntimeError):
    pass


class JobTimeoutError(TimeoutError):
    pass


def enqueue_ai_job(request: AiJobRequest) -> dict[str, Any]:
    start_job_workers()

    job_id = request.job_id or _generate_job_id(request)
    request = replace(request, job_id=job_id)
    now = _now_iso()
    estimated_total_seconds = _estimate_total_seconds(request)
    snapshot = {
        "jobId": job_id,
        "traceId": request.trace_id or job_id,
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
        "editedVideoRequested": _should_process_edited_video(request),
        "editedVideoUploadUrlRegistered": bool(request.edited_video_upload_url),
        "segmentationMode": request.segmentation_mode,
        "mediaDurationSeconds": request.media_duration_seconds,
        "estimatedProcessingSeconds": request.estimated_processing_seconds,
        "timeoutSeconds": request.timeout_seconds or _default_job_timeout_seconds(),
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
        "workerHeartbeatAt": None,
        "cancelRequested": False,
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


def cancel_ai_job(job_id: str) -> bool:
    snapshot = get_ai_job(job_id)
    if snapshot is None:
        return False
    status = str(snapshot.get("status") or "")
    if status in {"completed", "failed", "canceled"}:
        return True
    _update_job(
        job_id,
        status="canceled" if status == "queued" else status,
        currentStepLabel="AI 작업 취소 요청됨",
        cancelRequested=True,
        canceledAt=_now_iso(),
        estimatedRemainingSeconds=0 if status == "queued" else snapshot.get("estimatedRemainingSeconds"),
    )
    return True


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
        _ensure_job_active(job_id, request, started_at)
        _update_job(
            job_id,
            status="processing",
            progress=10,
            currentStepLabel="영상 입력 준비 중",
            queuePosition=0,
            startedAt=started_at_iso,
            workerHeartbeatAt=started_at_iso,
        )
        media_path, temp_media_path = _prepare_media_input(request)
        _validate_media_input(media_path, request)
        _ensure_job_active(job_id, request, started_at)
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
            workerHeartbeatAt=_now_iso(),
        )
        _ensure_job_active(job_id, request, started_at)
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
            _ensure_job_active(job_id, request, started_at)
            _update_job(
                job_id,
                progress=70,
                currentStepLabel="AI-003~AI-009 후속 처리 중",
                workerHeartbeatAt=_now_iso(),
            )
            result["pipelineResults"] = build_answer_pipeline_results(
                stt_result=result,
                request=stt_request,
                job_id=job_id,
                family_label=request.family_label,
                share_target=request.share_target,
            )

        if _should_process_edited_video(request):
            _ensure_job_active(job_id, request, started_at)
            _update_job(
                job_id,
                progress=85,
                currentStepLabel="AI-011 가공 영상 생성 및 업로드 중",
                workerHeartbeatAt=_now_iso(),
            )
            edited_video = _build_and_upload_edited_video(
                job_id=job_id,
                request=request,
                media_path=media_path,
                stt_result=result,
            )
            result["editedVideo"] = edited_video
            result.setdefault("pipelineResults", {})["AI-011"] = edited_video
            if not edited_video.get("uploaded"):
                result.setdefault("warnings", []).append("edited_video_upload_not_completed")
                if request.require_edited_video_upload:
                    fallback = build_fallback_result(
                        FallbackRequest(
                            job_id=job_id,
                            failed_step="AI-011",
                            question=request.question,
                            send_user=request.send_user,
                            send_role=request.send_role,
                            receive_user=request.receive_user,
                            receive_role=request.receive_role,
                            has_transcript=bool(result.get("transcript")),
                        )
                    )
                    fallback["fallbackReason"] = str(
                        edited_video.get("error") or edited_video.get("uploadError") or "edited_video_upload_failed"
                    )[:180]
                    result.setdefault("pipelineResults", {})["AI-010"] = fallback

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
        status = "canceled" if isinstance(exc, JobCanceledError) else "failed"
        label = "AI 작업 취소됨" if isinstance(exc, JobCanceledError) else "AI 처리 실패"
        _update_job(
            job_id,
            status=status,
            progress=None,
            currentStepLabel=label,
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
        _validate_media_url(parsed)
        suffix = Path(parsed.path).suffix or ".bin"
        with tempfile.NamedTemporaryFile(prefix="damso_ai_job_", suffix=suffix, delete=False) as fp:
            temp_path = Path(fp.name)
            try:
                timeout = float(os.getenv("DAMSO_MEDIA_DOWNLOAD_TIMEOUT_SEC", "30"))
                max_bytes = int(os.getenv("DAMSO_MEDIA_DOWNLOAD_MAX_BYTES", "0") or "0")
                downloaded = 0
                request = Request(media_url, headers={"User-Agent": "damso-ai/1.0"})
                with urlopen(request, timeout=timeout) as response:
                    _validate_media_response(response)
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
        if not _allow_file_media_url():
            raise RuntimeError("file:// mediaUrl is disabled. Set DAMSO_ALLOW_FILE_MEDIA_URL=true for local tests.")
        return parsed.path, None

    if parsed.scheme == "gs":
        return _download_gcs_url(media_url)

    raise RuntimeError(f"Unsupported mediaUrl scheme: {parsed.scheme or 'empty'}")


def _download_gcs_url(media_url: str) -> tuple[str, Path]:
    try:
        from google.cloud import storage  # type: ignore[import-not-found]
    except Exception as exc:
        raise RuntimeError("gs:// mediaUrl requires google-cloud-storage and GCS credentials.") from exc

    parsed = urlparse(media_url)
    bucket_name = parsed.netloc
    blob_name = parsed.path.lstrip("/")
    if not bucket_name or not blob_name:
        raise RuntimeError("gs:// mediaUrl must include bucket and object name.")

    suffix = Path(blob_name).suffix or ".bin"
    with tempfile.NamedTemporaryFile(prefix="damso_ai_job_gcs_", suffix=suffix, delete=False) as fp:
        temp_path = Path(fp.name)

    try:
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.download_to_filename(str(temp_path))
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    return str(temp_path), temp_path


def _validate_media_url(parsed_url: Any) -> None:
    allowed_hosts = _csv_env("DAMSO_MEDIA_URL_ALLOWED_HOSTS")
    if not allowed_hosts:
        return
    host = (parsed_url.hostname or "").lower()
    if host not in allowed_hosts:
        raise RuntimeError(f"mediaUrl host is not allowed: {host or 'empty'}")


def _validate_media_response(response: Any) -> None:
    allowed_types = _csv_env("DAMSO_MEDIA_ALLOWED_CONTENT_TYPES")
    if not allowed_types:
        return
    content_type = str(response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if content_type and content_type not in allowed_types:
        raise RuntimeError(f"mediaUrl content-type is not allowed: {content_type}")


def _validate_edited_video_upload_url(parsed_url: Any) -> None:
    allowed_hosts = _csv_env("DAMSO_EDITED_VIDEO_UPLOAD_ALLOWED_HOSTS")
    if not allowed_hosts:
        return
    host = (parsed_url.hostname or "").lower()
    if host not in allowed_hosts:
        raise RuntimeError(f"editedVideoUploadUrl host is not allowed: {host or 'empty'}")


def _signed_upload_provider(parsed_url: Any) -> str:
    host = (parsed_url.hostname or "").lower()
    query = (parsed_url.query or "").lower()
    if "googleapis.com" in host or "x-goog-" in query:
        return "gcs-signed-url"
    return "signed-url"


def _validate_media_input(media_path: str, request: AiJobRequest) -> None:
    if request.use_mock:
        return
    path = Path(media_path)
    if not path.exists():
        raise RuntimeError(f"media file not found: {media_path}")
    max_bytes = int(os.getenv("DAMSO_MEDIA_FILE_MAX_BYTES", "0") or "0")
    if max_bytes > 0 and path.stat().st_size > max_bytes:
        raise RuntimeError("media file exceeded DAMSO_MEDIA_FILE_MAX_BYTES.")
    max_duration = _env_float("DAMSO_MEDIA_MAX_DURATION_SEC", 0.0)
    if max_duration <= 0:
        return
    duration = request.media_duration_seconds or _probe_media_duration_seconds(str(path))
    if duration and duration > max_duration:
        raise RuntimeError("media duration exceeded DAMSO_MEDIA_MAX_DURATION_SEC.")


def _build_and_upload_edited_video(
    *,
    job_id: str,
    request: AiJobRequest,
    media_path: str,
    stt_result: dict[str, Any],
) -> dict[str, Any]:
    started_at = time.perf_counter()
    output_path = Path(tempfile.gettempdir()) / f"damso_edited_{job_id}_{uuid.uuid4().hex[:8]}.mp4"
    segments = [
        OverlaySegment.from_dict(item)
        for item in stt_result.get("segments", [])
        if isinstance(item, dict)
    ]
    overlay_request = OverlayRenderRequest(
        answer_id=request.answer_id,
        question_id=request.question_id,
        media_path=media_path,
        question=request.question,
        send_user=request.send_user,
        send_role=request.send_role,
        receive_user=request.receive_user,
        receive_role=request.receive_role,
        output_path=str(output_path),
        transcript=str(stt_result.get("transcript", "") or ""),
        segments=segments,
        language=str(stt_result.get("language") or request.language),
        speaker_hint=request.speaker_hint or f"{request.receive_user}({request.receive_role})",
        segmentation_mode=request.segmentation_mode or "namo-turn",
        upload_to_storage=False,
    )
    try:
        overlay_result = render_question_subtitle_overlay(
            overlay_request,
            run_stt_if_missing=False,
            provider_mode=request.provider_mode,
            model_name=request.model_name,
            openrouter_model=request.openrouter_model,
            device=request.device,
            compute_type=request.compute_type,
            beam_size=request.beam_size,
            vad_filter=request.vad_filter,
            segmentation_mode=request.segmentation_mode,
        )
        overlay_warnings = list(overlay_result.get("warnings") or [])
        upload_result = _upload_edited_video_to_url(
            output_path,
            request.edited_video_upload_url,
            method=request.edited_video_upload_method,
            content_type=request.edited_video_content_type,
        )
        uploaded = bool(upload_result.get("uploaded"))
        result = {
            "requested": True,
            "uploaded": uploaded,
            "editedVideoUploadUrlRegistered": bool(request.edited_video_upload_url),
            "editedVideoUploadMethod": request.edited_video_upload_method.upper(),
            "editedVideoContentType": request.edited_video_content_type,
            "segmentationMode": request.segmentation_mode,
            "transcriptSource": "AI-002 faster-whisper segments",
            "outputMediaPath": str(output_path),
            "captionSegmentCount": len(overlay_result.get("captionSegments") or []),
            "sourceSegmentCount": len(overlay_result.get("sourceSegments") or []),
            "upload": upload_result,
            "warnings": [*overlay_warnings, *([] if uploaded else ["edited_video_upload_not_completed"])],
            "meta": {
                "team": "담소",
                "app": "살아있는 회고록",
                "renderer": "ffmpeg_drawtext",
                "vadModel": request.segmentation_mode,
                "overlayProcessingSec": (overlay_result.get("meta") or {}).get("processingSec"),
                "processingSec": round(time.perf_counter() - started_at, 2),
            },
        }
        if overlay_result.get("style"):
            result["style"] = overlay_result["style"]
        if overlay_result.get("captionSegments"):
            result["captionSegments"] = overlay_result["captionSegments"]
        if upload_result.get("error"):
            result["uploadError"] = upload_result["error"]
        return result
    except Exception as exc:
        return {
            "requested": True,
            "uploaded": False,
            "editedVideoUploadUrlRegistered": bool(request.edited_video_upload_url),
            "segmentationMode": request.segmentation_mode,
            "transcriptSource": "AI-002 faster-whisper segments",
            "outputMediaPath": str(output_path),
            "warnings": ["edited_video_failed"],
            "error": f"{type(exc).__name__}: {str(exc)[:240]}",
            "meta": {
                "team": "담소",
                "app": "살아있는 회고록",
                "processingSec": round(time.perf_counter() - started_at, 2),
            },
        }
    finally:
        if not _keep_edited_video_file():
            output_path.unlink(missing_ok=True)


def _upload_edited_video_to_url(
    media_path: Path,
    upload_url: str | None,
    *,
    method: str,
    content_type: str,
) -> dict[str, Any]:
    if not upload_url:
        return {
            "requested": False,
            "uploaded": False,
            "skippedReason": "editedVideoUploadUrl is not provided.",
        }
    if not media_path.exists():
        return {
            "requested": True,
            "uploaded": False,
            "error": f"edited video file not found: {media_path}",
        }

    parsed = urlparse(upload_url)
    if parsed.scheme == "file":
        target = Path(parsed.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(media_path, target)
        return {
            "requested": True,
            "uploaded": True,
            "provider": "file",
            "method": "COPY",
            "storageUri": f"file://{target}",
            "sizeBytes": media_path.stat().st_size,
        }

    if parsed.scheme not in {"http", "https"}:
        return {
            "requested": True,
            "uploaded": False,
            "error": f"unsupported editedVideoUploadUrl scheme: {parsed.scheme or 'empty'}",
        }

    upload_method = (method or "PUT").upper()
    if upload_method not in {"PUT", "POST"}:
        return {
            "requested": True,
            "uploaded": False,
            "error": f"unsupported edited video upload method: {upload_method}",
        }

    _validate_edited_video_upload_url(parsed)
    body = media_path.read_bytes()
    headers = {
        "Content-Type": content_type or "video/mp4",
        "Content-Length": str(len(body)),
        "User-Agent": "damso-ai/1.0",
    }
    timeout = float(os.getenv("DAMSO_EDITED_VIDEO_UPLOAD_TIMEOUT_SEC", "60"))
    try:
        request = Request(upload_url, data=body, headers=headers, method=upload_method)
        with urlopen(request, timeout=timeout) as response:
            status_code = int(response.status)
        return {
            "requested": True,
            "uploaded": 200 <= status_code < 300,
            "provider": _signed_upload_provider(parsed),
            "method": upload_method,
            "statusCode": status_code,
            "sizeBytes": len(body),
            "uploadedAt": _now_iso(),
        }
    except Exception as exc:
        return {
            "requested": True,
            "uploaded": False,
            "provider": _signed_upload_provider(parsed),
            "method": upload_method,
            "sizeBytes": len(body),
            "error": f"{type(exc).__name__}: {str(exc)[:240]}",
        }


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
    _record_callback_failure(job_id, request, last_delivery)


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
    status_label = "canceled" if isinstance(exc, JobCanceledError) else "failed"
    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": request.interview_context,
        "transcript": "",
        "segments": [],
        "warnings": ["job_worker_failed"],
        "pipelineResults": {
            "AI-008": {**status, "status": status_label},
            "AI-010": fallback,
        },
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "jobMode": _job_mode_label(),
            "usedFallback": True,
        },
    }


def _ensure_job_active(job_id: str, request: AiJobRequest, started_at: float) -> None:
    snapshot = _get_raw_job_snapshot(job_id)
    if isinstance(snapshot, dict) and snapshot.get("cancelRequested"):
        raise JobCanceledError(f"AI job canceled: {job_id}")
    timeout_seconds = _coerce_float(request.timeout_seconds) or _default_job_timeout_seconds()
    if timeout_seconds > 0 and time.perf_counter() - started_at > timeout_seconds:
        raise JobTimeoutError(f"AI job timed out after {timeout_seconds:.1f}s: {job_id}")


def _get_raw_job_snapshot(job_id: str) -> dict[str, Any] | None:
    if _use_redis():
        return _get_ai_job_redis(job_id)
    with _LOCK:
        snapshot = _JOBS.get(job_id)
        return copy.deepcopy(snapshot) if snapshot is not None else None


def _record_callback_failure(
    job_id: str,
    request: AiJobRequest,
    delivery: dict[str, Any],
) -> None:
    payload = {
        "jobId": job_id,
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "callbackUrlRegistered": bool(request.callback_url),
        "delivery": delivery,
        "recordedAt": _now_iso(),
    }
    if _use_redis():
        try:
            _redis_client().rpush(_redis_callback_dlq_key(), _json_dumps(payload))
        except Exception:
            _reset_redis_client()
    else:
        with _LOCK:
            _JOBS.setdefault("_callbackFailures", {}).setdefault(job_id, payload)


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
        if status in {"completed", "failed", "canceled"}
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
    if _should_process_edited_video(request):
        base += _env_float("DAMSO_AI_EDITED_VIDEO_ESTIMATE_BASE_SEC", 15.0)
        factor += _env_float("DAMSO_AI_EDITED_VIDEO_ESTIMATE_PER_MEDIA_SEC", 0.75)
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
    if bool(snapshot.get("editedVideoRequested")):
        base += _env_float("DAMSO_AI_EDITED_VIDEO_ESTIMATE_BASE_SEC", 15.0)
        factor += _env_float("DAMSO_AI_EDITED_VIDEO_ESTIMATE_PER_MEDIA_SEC", 0.75)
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


def _should_process_edited_video(request: AiJobRequest) -> bool:
    if request.process_edited_video is not None:
        return bool(request.process_edited_video)
    return bool(request.edited_video_upload_url)


def _keep_edited_video_file() -> bool:
    return os.getenv("DAMSO_KEEP_EDITED_VIDEO_FILE", "").strip().lower() in {"1", "true", "yes", "y"}


def _allow_file_media_url() -> bool:
    return os.getenv("DAMSO_ALLOW_FILE_MEDIA_URL", "true").strip().lower() in {"1", "true", "yes", "y"}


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


def _default_job_timeout_seconds() -> float:
    return _env_float("DAMSO_AI_JOB_TIMEOUT_SEC", 900.0)


def _csv_env(name: str) -> set[str]:
    raw = os.getenv(name, "")
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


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


def _redis_callback_dlq_key() -> str:
    return f"{_redis_prefix()}:callbacks:failed"


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _json_loads(value: str | bytes) -> Any:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    return json.loads(value)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
