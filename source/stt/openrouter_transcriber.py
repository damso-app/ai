from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from source.common.interview_context import context_from_object
from source.common.openrouter_client import load_ai_env
from source.stt.schema import SttRequest

DEFAULT_OPENROUTER_STT_MODEL = "microsoft/mai-transcribe-1.5"
OPENROUTER_STT_URL = "https://openrouter.ai/api/v1/audio/transcriptions"
SUPPORTED_AUDIO_FORMATS = {"wav", "mp3", "flac", "m4a", "ogg", "webm", "aac"}
VIDEO_FORMAT_FALLBACK = {"mov": "m4a", "mp4": "m4a"}


@dataclass(frozen=True)
class PreparedAudio:
    data: str
    format: str
    warnings: list[str]


def transcribe_with_openrouter(
    request: SttRequest,
    media_path: Path,
    *,
    model: str = DEFAULT_OPENROUTER_STT_MODEL,
    temperature: float = 0.0,
    timeout: int = 90,
) -> dict[str, Any]:
    started_at = time.perf_counter()
    prepared = _prepare_audio(media_path)
    payload: dict[str, Any] = {
        "model": model,
        "input_audio": {
            "data": prepared.data,
            "format": prepared.format,
        },
        "temperature": temperature,
    }
    if request.language:
        payload["language"] = request.language

    raw = _post_transcription(payload, timeout=timeout)
    text = str(raw.get("text", "")).strip()
    if not text:
        raise RuntimeError("OpenRouter STT returned empty text.")

    usage = raw.get("usage", {}) if isinstance(raw.get("usage"), dict) else {}
    seconds = float(usage.get("seconds", 0.0) or 0.0)
    end_ms = int(seconds * 1000) if seconds > 0 else 0

    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": context_from_object(request),
        "language": request.language or "ko",
        "transcript": text,
        "segments": [{"startMs": 0, "endMs": end_ms, "text": text}],
        "confidence": 0.92,
        "warnings": prepared.warnings,
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "provider": "openrouter_stt",
            "model": model,
            "audioFormat": prepared.format,
            "usage": usage,
            "processingSec": round(time.perf_counter() - started_at, 2),
            "usedFallback": False,
        },
    }


def _post_transcription(payload: dict[str, Any], *, timeout: int) -> dict[str, Any]:
    load_ai_env()
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEy")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set.")

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        OPENROUTER_STT_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://localhost:8000"),
            "X-OpenRouter-Title": os.getenv("OPENROUTER_APP_TITLE", "Damso Living Memoir"),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OpenRouter STT HTTP {exc.code}: {detail[:500]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"OpenRouter STT request failed: {exc}") from exc

    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise RuntimeError("OpenRouter STT returned a non-object response.")
    return parsed


def _prepare_audio(media_path: Path) -> PreparedAudio:
    suffix = media_path.suffix.lower().lstrip(".")
    if suffix in SUPPORTED_AUDIO_FORMATS:
        return PreparedAudio(
            data=base64.b64encode(media_path.read_bytes()).decode("ascii"),
            format=suffix,
            warnings=[],
        )

    converted = _convert_to_m4a_with_ffmpeg(media_path)
    if converted:
        converted_path, warning = converted
        try:
            return PreparedAudio(
                data=base64.b64encode(converted_path.read_bytes()).decode("ascii"),
                format="m4a",
                warnings=[warning],
            )
        finally:
            converted_path.unlink(missing_ok=True)

    converted = _convert_to_wav_with_pyav(media_path)
    if converted:
        converted_path, warning = converted
        try:
            return PreparedAudio(
                data=base64.b64encode(converted_path.read_bytes()).decode("ascii"),
                format="wav",
                warnings=[warning],
            )
        finally:
            converted_path.unlink(missing_ok=True)

    fallback_format = VIDEO_FORMAT_FALLBACK.get(suffix)
    if fallback_format:
        return PreparedAudio(
            data=base64.b64encode(media_path.read_bytes()).decode("ascii"),
            format=fallback_format,
            warnings=[f"ffmpeg_unavailable_sent_{suffix}_as_{fallback_format}"],
        )

    raise RuntimeError(f"Unsupported audio format for OpenRouter STT: {suffix or 'unknown'}")


def _convert_to_m4a_with_ffmpeg(media_path: Path) -> tuple[Path, str] | None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None

    fd, output_name = tempfile.mkstemp(prefix="damso_stt_", suffix=".m4a")
    os.close(fd)
    output_path = Path(output_name)
    command = [
        ffmpeg,
        "-y",
        "-i",
        str(media_path),
        "-vn",
        "-acodec",
        "aac",
        "-b:a",
        "128k",
        str(output_path),
    ]
    completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if completed.returncode != 0:
        output_path.unlink(missing_ok=True)
        detail = completed.stderr.decode("utf-8", errors="replace")[-500:]
        raise RuntimeError(f"ffmpeg audio extraction failed: {detail}")
    return output_path, "converted_to_m4a_for_openrouter"


def _convert_to_wav_with_pyav(media_path: Path) -> tuple[Path, str] | None:
    try:
        import av
    except ImportError:
        return None

    fd, output_name = tempfile.mkstemp(prefix="damso_stt_", suffix=".wav")
    os.close(fd)
    output_path = Path(output_name)

    try:
        container = av.open(str(media_path))
        audio_stream = next((stream for stream in container.streams if stream.type == "audio"), None)
        if audio_stream is None:
            raise RuntimeError("no audio stream found")

        resampler = av.audio.resampler.AudioResampler(format="s16", layout="mono", rate=16000)
        with wave.open(str(output_path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(16000)
            for packet in container.demux(audio_stream):
                for frame in packet.decode():
                    resampled_frames = resampler.resample(frame)
                    if resampled_frames is None:
                        continue
                    if not isinstance(resampled_frames, list):
                        resampled_frames = [resampled_frames]
                    for resampled_frame in resampled_frames:
                        wav_file.writeframes(resampled_frame.to_ndarray().tobytes())
    except Exception as exc:
        output_path.unlink(missing_ok=True)
        raise RuntimeError(f"PyAV audio extraction failed: {type(exc).__name__}: {str(exc)[:240]}") from exc

    return output_path, "converted_to_wav_for_openrouter_pyav"
