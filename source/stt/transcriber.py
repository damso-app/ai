from __future__ import annotations

import math
import os
import sys
import time
from pathlib import Path
from typing import Any, Literal

from source.common.interview_context import context_from_object
from source.stt.openrouter_transcriber import (
    DEFAULT_OPENROUTER_STT_MODEL,
    transcribe_with_openrouter,
)
from source.stt.schema import SttRequest

AI_ROOT = Path(__file__).resolve().parents[2]
LOCAL_FASTER_WHISPER_PATH = AI_ROOT / "source" / "stt" / "faster-whisper"
DEFAULT_LOCAL_WHISPER_MODEL_PATH = AI_ROOT / "source" / "models" / "faster-whisper-large-v3-turbo"
DEFAULT_WHISPER_MODEL = (
    str(DEFAULT_LOCAL_WHISPER_MODEL_PATH)
    if DEFAULT_LOCAL_WHISPER_MODEL_PATH.exists()
    else "large-v3-turbo"
)
DEFAULT_WHISPER_NUM_WORKERS = 8
FALLBACK_WHISPER_MODELS = ("turbo", "mobiuslabsgmbh/faster-whisper-large-v3-turbo")
SttProviderMode = Literal["auto", "openrouter", "faster-whisper", "local"]

_MODEL_CACHE: dict[tuple[str, str, str, int], Any] = {}


def transcribe_media(
    request: SttRequest,
    *,
    use_mock: bool = False,
    model_name: str | None = None,
    openrouter_model: str | None = None,
    provider_mode: SttProviderMode = "auto",
    device: str | None = None,
    compute_type: str | None = None,
    beam_size: int = 5,
    vad_filter: bool = True,
) -> dict[str, Any]:
    selected_model = model_name or os.getenv("DAMSO_STT_MODEL", DEFAULT_WHISPER_MODEL)
    selected_openrouter_model = (
        openrouter_model
        or os.getenv("DAMSO_OPENROUTER_STT_MODEL")
        or DEFAULT_OPENROUTER_STT_MODEL
    )
    selected_device = device or os.getenv("DAMSO_STT_DEVICE", "cuda")
    selected_compute_type = compute_type or os.getenv("DAMSO_STT_COMPUTE_TYPE", "float16")

    if use_mock:
        return _mock_response(request, selected_model, "mock")

    media_path = _resolve_media_path(request.media_path)
    if not media_path:
        return _failed_response(request, selected_model, "mediaPath is empty.")
    if not media_path.exists():
        return _failed_response(request, selected_model, f"media file not found: {request.media_path}")

    if provider_mode == "openrouter":
        try:
            return transcribe_with_openrouter(
                request,
                media_path,
                model=selected_openrouter_model,
            )
        except Exception as exc:
            return _failed_response(
                request,
                selected_openrouter_model,
                f"OpenRouter STT failed: {type(exc).__name__}: {str(exc)[:180]}",
                provider="openrouter_stt",
            )

    if provider_mode in {"faster-whisper", "local"}:
        return _transcribe_with_faster_whisper(
            request,
            media_path,
            selected_model=selected_model,
            selected_device=selected_device,
            selected_compute_type=selected_compute_type,
            beam_size=beam_size,
            vad_filter=vad_filter,
        )

    local_result = _transcribe_with_faster_whisper(
        request,
        media_path,
        selected_model=selected_model,
        selected_device=selected_device,
        selected_compute_type=selected_compute_type,
        beam_size=beam_size,
        vad_filter=vad_filter,
    )
    local_warnings = local_result.get("warnings", [])
    local_transcript = str(local_result.get("transcript", "") or "").strip()
    local_failed = (
        "stt_failed" in local_warnings
        or not local_transcript
        or local_transcript == "[불명확]"
    )
    if not local_failed:
        local_result.setdefault("meta", {})["primaryProvider"] = "faster_whisper"
        return local_result

    try:
        result = transcribe_with_openrouter(
            request,
            media_path,
            model=selected_openrouter_model,
        )
    except Exception as exc:
        local_result.setdefault("warnings", []).append(
            f"fallback_openrouter_failed:{type(exc).__name__}:{str(exc)[:160]}"
        )
        local_result.setdefault("meta", {})["fallbackFromProvider"] = "faster_whisper"
        local_result.setdefault("meta", {})["fallbackToProvider"] = "openrouter_stt"
        local_result.setdefault("meta", {})["fallbackModel"] = selected_openrouter_model
        return local_result

    fallback_reason = f"primary_faster_whisper_failed:{_first_warning(local_result)}"
    result.setdefault("warnings", []).append(fallback_reason)
    result_meta = result.setdefault("meta", {})
    result_meta["usedFallback"] = True
    result_meta["fallbackReason"] = fallback_reason
    result_meta["fallbackFromProvider"] = "faster_whisper"
    result_meta["fallbackToProvider"] = "openrouter_stt"
    result_meta["primaryModel"] = selected_model
    return result


def _transcribe_with_faster_whisper(
    request: SttRequest,
    media_path: Path,
    *,
    selected_model: str,
    selected_device: str,
    selected_compute_type: str,
    beam_size: int,
    vad_filter: bool,
) -> dict[str, Any]:

    started_at = time.perf_counter()
    try:
        model, effective_model, effective_device, effective_compute_type = _load_model(
            selected_model,
            selected_device,
            selected_compute_type,
        )
        segments_iter, info = model.transcribe(
            str(media_path),
            language=request.language or "ko",
            task="transcribe",
            beam_size=beam_size,
            vad_filter=vad_filter,
            initial_prompt=_initial_prompt(request),
        )
        raw_segments = list(segments_iter)
    except Exception as exc:
        return _failed_response(request, selected_model, f"{type(exc).__name__}: {str(exc)[:180]}")

    segments: list[dict[str, Any]] = []
    no_speech_scores: list[float] = []
    for segment in raw_segments:
        text = str(getattr(segment, "text", "")).strip()
        no_speech_prob = float(getattr(segment, "no_speech_prob", 0.0) or 0.0)
        no_speech_scores.append(no_speech_prob)
        if not text or no_speech_prob >= 0.85:
            text = "[불명확]"
        segments.append(
            {
                "startMs": max(0, int(float(getattr(segment, "start", 0.0)) * 1000)),
                "endMs": max(0, int(float(getattr(segment, "end", 0.0)) * 1000)),
                "text": text,
            }
        )

    transcript = " ".join(
        segment["text"] for segment in segments if segment["text"] and segment["text"] != "[불명확]"
    ).strip()
    warnings: list[str] = []
    if not transcript:
        transcript = "[불명확]"
        warnings.append("empty_or_unclear_transcript")

    language_probability = float(getattr(info, "language_probability", 0.0) or 0.0)
    avg_no_speech = sum(no_speech_scores) / len(no_speech_scores) if no_speech_scores else 0.0
    confidence = _clamp(language_probability * (1.0 - avg_no_speech), 0.0, 1.0)

    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": context_from_object(request),
        "language": str(getattr(info, "language", request.language or "ko") or request.language or "ko"),
        "transcript": transcript,
        "segments": segments,
        "confidence": round(confidence, 3),
        "warnings": warnings,
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "provider": "faster_whisper",
            "model": effective_model,
            "device": effective_device,
            "computeType": effective_compute_type,
            "numWorkers": _env_int("DAMSO_WHISPER_NUM_WORKERS", DEFAULT_WHISPER_NUM_WORKERS),
            "processingSec": round(time.perf_counter() - started_at, 2),
            "usedFallback": False,
        },
    }


def _load_model(model_name: str, device: str, compute_type: str) -> tuple[Any, str, str, str]:
    _ensure_local_faster_whisper_on_path()
    from faster_whisper import WhisperModel

    num_workers = _env_int("DAMSO_WHISPER_NUM_WORKERS", DEFAULT_WHISPER_NUM_WORKERS)
    cache_key = (model_name, device, compute_type, num_workers)
    if cache_key in _MODEL_CACHE:
        return _MODEL_CACHE[cache_key], model_name, device, compute_type

    errors: list[str] = []
    for candidate in (model_name, *FALLBACK_WHISPER_MODELS):
        cache_key = (candidate, device, compute_type, num_workers)
        if cache_key in _MODEL_CACHE:
            return _MODEL_CACHE[cache_key], candidate, device, compute_type
        try:
            model = WhisperModel(
                candidate,
                device=device,
                compute_type=compute_type,
                num_workers=num_workers,
            )
            _MODEL_CACHE[cache_key] = model
            return model, candidate, device, compute_type
        except Exception as exc:
            errors.append(f"{candidate}: {type(exc).__name__}: {str(exc)[:120]}")
            if device == "cuda":
                try:
                    model = WhisperModel(
                        candidate,
                        device="cpu",
                        compute_type="int8",
                        num_workers=num_workers,
                    )
                    _MODEL_CACHE[(candidate, "cpu", "int8", num_workers)] = model
                    return model, candidate, "cpu", "int8"
                except Exception as cpu_exc:
                    errors.append(f"{candidate}/cpu: {type(cpu_exc).__name__}: {str(cpu_exc)[:120]}")

    raise RuntimeError("; ".join(errors))


def _ensure_local_faster_whisper_on_path() -> None:
    if LOCAL_FASTER_WHISPER_PATH.exists():
        path_value = str(LOCAL_FASTER_WHISPER_PATH)
        if path_value not in sys.path:
            sys.path.insert(0, path_value)


def _first_warning(result: dict[str, Any]) -> str:
    warnings = result.get("warnings", [])
    if isinstance(warnings, list) and warnings:
        return str(warnings[0])[:160]
    return "unknown_error"


def _env_int(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def _resolve_media_path(raw_path: str) -> Path | None:
    value = str(raw_path or "").strip()
    if not value:
        return None

    candidate = Path(value)
    candidates = [candidate]
    if not candidate.is_absolute():
        candidates.append(AI_ROOT / value)
        if value.startswith("ai/"):
            candidates.append(AI_ROOT / value[3:])

    for item in candidates:
        if item.exists():
            return item.resolve()
    return candidates[-1].resolve() if candidates else None


def _initial_prompt(request: SttRequest) -> str:
    speaker = request.speaker_hint or "가족"
    if request.question:
        return (
            "한국어 가족 회고록 인터뷰입니다. "
            f"질문은 '{request.question}'입니다. "
            f"보내는 사람은 {request.send_user}({request.send_role})이고 "
            f"답변 화자는 {speaker}입니다. "
            "질문에 대한 답변 발화를 자연스러운 한국어로 받아씁니다."
        )
    return (
        "한국어 가족 회고록 인터뷰입니다. "
        f"보내는 사람은 {request.send_user}({request.send_role})이고 "
        f"답변 화자는 {speaker}입니다. 발화를 자연스러운 한국어로 받아씁니다."
    )


def _mock_response(request: SttRequest, model: str, reason: str) -> dict[str, Any]:
    text = "항상 건강하고 네가 하고 싶은 일을 했으면 좋겠어. 그게 제일 바라는 거야."
    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": context_from_object(request),
        "language": request.language or "ko",
        "transcript": text,
        "segments": [{"startMs": 0, "endMs": 6200, "text": text}],
        "confidence": 0.91,
        "warnings": [],
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "provider": "mock_stt",
            "model": model,
            "usedFallback": True,
            "fallbackReason": reason,
        },
    }


def _failed_response(
    request: SttRequest,
    model: str,
    reason: str,
    *,
    provider: str = "faster_whisper",
) -> dict[str, Any]:
    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": context_from_object(request),
        "language": request.language or "ko",
        "transcript": "",
        "segments": [],
        "confidence": 0.0,
        "warnings": ["stt_failed", reason[:220]],
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "provider": provider,
            "model": model,
            "usedFallback": True,
            "fallbackReason": reason[:220],
        },
    }


def _clamp(value: float, min_value: float, max_value: float) -> float:
    if math.isnan(value):
        return min_value
    return max(min_value, min(max_value, value))
