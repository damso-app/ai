from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
import time
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from typing import Any

from source.common.interview_context import context_from_object
from source.overlay.segmentation import build_segmented_captions, prewarm_segmentation_model
from source.overlay.schema import OverlayRenderRequest, OverlaySegment
from source.storage import StorageUploadConfig, upload_media_file
from source.stt import SttRequest, transcribe_media

AI_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_QUESTION_FONT = AI_ROOT / "source" / "assets" / "fonts" / "BMJUA" / "BMJUA_ttf.ttf"
DEFAULT_SUBTITLE_FONT_CANDIDATES = (
    Path("/usr/share/fonts/truetype/nanum/NanumSquareRoundB.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
    Path("/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"),
    DEFAULT_QUESTION_FONT,
)

QUESTION_COLOR = "0xF9F5E5"
SUBTITLE_COLOR = "0xE4CD34"
QUESTION_BORDER_COLOR = "black@0.72"
SUBTITLE_BORDER_COLOR = "0x1C1600@0.86"


def render_question_subtitle_overlay(
    request: OverlayRenderRequest,
    *,
    run_stt_if_missing: bool = True,
    provider_mode: str = "auto",
    model_name: str | None = None,
    openrouter_model: str | None = None,
    device: str | None = None,
    compute_type: str | None = None,
    beam_size: int = 5,
    vad_filter: bool = True,
    segmentation_mode: str | None = None,
    overwrite: bool = True,
) -> dict[str, Any]:
    started_at = time.perf_counter()
    timings: dict[str, float | bool] = {}
    media_path = _resolve_media_path(request.media_path)
    if not media_path or not media_path.exists():
        return _failed_response(request, f"media file not found: {request.media_path}")

    stt_result: dict[str, Any] | None = None
    source_segments = _normalize_segments(request.segments)
    transcript = request.transcript
    selected_segmentation_mode = segmentation_mode or request.segmentation_mode or "namo-turn"
    prewarm_executor: ThreadPoolExecutor | None = None
    prewarm_future: Future | None = None
    prewarm_started_at = 0.0
    if run_stt_if_missing and not source_segments and _is_namo_mode(selected_segmentation_mode):
        prewarm_started_at = time.perf_counter()
        prewarm_executor = ThreadPoolExecutor(max_workers=1)
        prewarm_future = prewarm_executor.submit(
            prewarm_segmentation_model,
            selected_segmentation_mode,
        )
        timings["parallelNamoPrewarmEnabled"] = True

    if run_stt_if_missing and not source_segments:
        stt_request = SttRequest(
            answer_id=request.answer_id,
            question_id=request.question_id,
            question=request.question,
            send_user=request.send_user,
            send_role=request.send_role,
            receive_user=request.receive_user,
            receive_role=request.receive_role,
            media_path=str(media_path),
            language=request.language,
            speaker_hint=request.speaker_hint,
        )
        stt_started_at = time.perf_counter()
        stt_result = transcribe_media(
            stt_request,
            use_mock=False,
            provider_mode=provider_mode,  # type: ignore[arg-type]
            model_name=model_name,
            openrouter_model=openrouter_model,
            device=device,
            compute_type=compute_type,
            beam_size=beam_size,
            vad_filter=vad_filter,
        )
        timings["sttSec"] = round(time.perf_counter() - stt_started_at, 2)
        source_segments = _normalize_segments(
            [OverlaySegment.from_dict(item) for item in stt_result.get("segments", [])]
        )
        transcript = str(stt_result.get("transcript", "") or "").strip()

    prewarm_warnings: list[str] = []
    if prewarm_future is not None:
        try:
            prewarm_future.result()
        except Exception as exc:
            prewarm_warnings.append(f"namo_prewarm_failed:{type(exc).__name__}:{str(exc)[:220]}")
        finally:
            timings["namoPrewarmWallSec"] = round(time.perf_counter() - prewarm_started_at, 2)
            if prewarm_executor is not None:
                prewarm_executor.shutdown(wait=False, cancel_futures=False)

    if not source_segments:
        return _failed_response(request, "subtitle segments are empty.")

    output_path = _resolve_output_path(request, media_path)
    if output_path.exists() and not overwrite:
        return _failed_response(request, f"output file already exists: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    probe = _probe_video(media_path)
    style = _build_style(probe["width"], probe["height"])
    segmentation_started_at = time.perf_counter()
    caption_segments, segmentation_meta, segmentation_warnings = build_segmented_captions(
        source_segments,
        media_path=media_path,
        mode=selected_segmentation_mode,
        max_chars_per_caption=style["subtitleMaxCharsPerCaption"],
    )
    timings["segmentationSec"] = round(time.perf_counter() - segmentation_started_at, 2)

    try:
        with tempfile.TemporaryDirectory(prefix="damso_overlay_") as temp_dir:
            render_started_at = time.perf_counter()
            filter_complex = _build_filter_complex(
                request,
                caption_segments,
                style,
                Path(temp_dir),
            )
            command = [
                "ffmpeg",
                "-y" if overwrite else "-n",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(media_path),
                "-filter_complex",
                filter_complex,
                "-map",
                "[vout]",
                "-map",
                "0:a?",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "22",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                "-movflags",
                "+faststart",
                str(output_path),
            ]
            subprocess.run(command, check=True, capture_output=True, text=True)
            timings["ffmpegRenderSec"] = round(time.perf_counter() - render_started_at, 2)
    except FileNotFoundError:
        return _failed_response(request, "ffmpeg is not installed or not on PATH.")
    except subprocess.CalledProcessError as exc:
        reason = (exc.stderr or exc.stdout or str(exc)).strip()
        return _failed_response(request, f"ffmpeg render failed: {reason[:500]}")

    storage_result = upload_media_file(
        output_path,
        StorageUploadConfig.from_env(
            enabled=request.upload_to_storage,
            provider=request.storage_provider,
            bucket=request.storage_bucket,
            prefix=request.storage_prefix,
            object_name=request.storage_object_name,
            public_base_url=request.storage_public_base_url,
            require_upload=request.require_storage_upload,
        ),
        answer_id=request.answer_id,
        question_id=request.question_id,
        metadata={
            "team": "damso",
            "app": "living-memoir",
            "answer_id": request.answer_id,
            "question_id": request.question_id,
        },
    )
    storage_warnings = _storage_warnings(storage_result.to_dict())

    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": context_from_object(request),
        "inputMediaPath": str(media_path),
        "outputMediaPath": str(output_path),
        "outputMediaUrl": storage_result.media_url,
        "storageKey": storage_result.storage_key,
        "storage": storage_result.to_dict(),
        "transcript": transcript,
        "sourceSegments": [segment.to_dict() for segment in source_segments],
        "captionSegments": [segment.to_dict() for segment in caption_segments],
        "style": {
            "questionFont": str(style["questionFont"]),
            "subtitleFont": str(style["subtitleFont"]),
            "questionColor": "#F9F5E5",
            "questionBackgroundColor": "black@0.64",
            "subtitleColor": "#E4CD34",
            "textAlignment": "line_center",
            "questionPosition": "top_center_always_on",
            "subtitlePosition": "bottom_center_timed",
            "questionFontSize": style["questionFontSize"],
            "subtitleFontSize": style["subtitleFontSize"],
        },
        "warnings": [*prewarm_warnings, *segmentation_warnings, *storage_warnings],
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "renderer": "ffmpeg_drawtext",
            **segmentation_meta,
            "sttProvider": (stt_result or {}).get("meta", {}).get("provider"),
            "sttModel": (stt_result or {}).get("meta", {}).get("model"),
            "sourceSegmentCount": len(source_segments),
            "captionSegmentCount": len(caption_segments),
            "videoWidth": probe["width"],
            "videoHeight": probe["height"],
            "durationSec": probe["durationSec"],
            "timings": timings,
            "processingSec": round(time.perf_counter() - started_at, 2),
            "storageUploaded": storage_result.uploaded,
            "storageProvider": storage_result.provider,
        },
    }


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
    return candidates[-1].resolve()


def _resolve_output_path(request: OverlayRenderRequest, media_path: Path) -> Path:
    if request.output_path:
        output_path = Path(request.output_path)
        if not output_path.is_absolute():
            output_path = AI_ROOT / output_path
        return output_path.resolve()

    slug = _slugify(request.answer_id or media_path.stem)
    return (AI_ROOT / "tmp" / f"AI-011-overlay-{slug}-{uuid.uuid4().hex[:8]}.mp4").resolve()


def _probe_video(media_path: Path) -> dict[str, Any]:
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,duration:format=duration",
        "-of",
        "json",
        str(media_path),
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    data = json.loads(result.stdout or "{}")
    stream = (data.get("streams") or [{}])[0]
    duration = stream.get("duration") or (data.get("format") or {}).get("duration") or 0
    return {
        "width": max(1, int(stream.get("width") or 1)),
        "height": max(1, int(stream.get("height") or 1)),
        "durationSec": round(float(duration or 0), 3),
    }


def _build_style(width: int, height: int) -> dict[str, Any]:
    question_font_size = _clamp_int(int(width / 18.5), 37, 68)
    subtitle_font_size = _clamp_int(int((width / 18) * 1.1), 40, 70)
    subtitle_chars_per_line = _clamp_int(int((width * 0.76) / max(1, subtitle_font_size)), 10, 18)
    return {
        "questionFont": _first_existing((DEFAULT_QUESTION_FONT, *DEFAULT_SUBTITLE_FONT_CANDIDATES)),
        "subtitleFont": _first_existing(DEFAULT_SUBTITLE_FONT_CANDIDATES),
        "questionFontSize": question_font_size,
        "subtitleFontSize": subtitle_font_size,
        "questionLineSpacing": max(6, int(question_font_size * 0.18)),
        "subtitleLineSpacing": max(4, int(subtitle_font_size * 0.12)),
        "questionMaxCharsPerLine": _clamp_int(int((width * 0.98) / max(1, question_font_size)), 10, 19),
        "subtitleMaxCharsPerLine": subtitle_chars_per_line,
        "subtitleMaxCharsPerCaption": max(10, int(subtitle_chars_per_line * 1.28)),
        "questionY": max(54, int(height * 0.09)),
        "subtitleBottomMargin": max(120, int(height * 0.15)),
    }


def _build_filter_complex(
    request: OverlayRenderRequest,
    caption_segments: list[OverlaySegment],
    style: dict[str, Any],
    temp_dir: Path,
) -> str:
    question_lines = _wrap_lines(request.question, int(style["questionMaxCharsPerLine"]))
    filters: list[str] = []
    question_step = int(style["questionFontSize"]) + int(style["questionLineSpacing"])
    for line_index, line in enumerate(question_lines):
        line_path = temp_dir / f"question_{line_index:02d}.txt"
        line_path.write_text(line, encoding="utf-8")
        filters.append(
            _drawtext_filter(
                font_path=Path(style["questionFont"]),
                text_path=line_path,
                font_size=int(style["questionFontSize"]),
                font_color=QUESTION_COLOR,
                border_color=QUESTION_BORDER_COLOR,
                border_width=3,
                shadow_color="black@0.72",
                shadow_x=4,
                shadow_y=4,
                line_spacing=int(style["questionLineSpacing"]),
                x_expr="(w-text_w)/2",
                y_expr=f"{style['questionY']}+{line_index * question_step}",
                box_color="black@0.64",
                box_border_width=max(8, int(style["questionFontSize"] * 0.25)),
            )
        )

    for index, segment in enumerate(caption_segments):
        caption_lines = _wrap_lines(segment.text, int(style["subtitleMaxCharsPerLine"]))
        subtitle_step = int(style["subtitleFontSize"]) + int(style["subtitleLineSpacing"])
        subtitle_block_height = (
            len(caption_lines) * int(style["subtitleFontSize"])
            + max(0, len(caption_lines) - 1) * int(style["subtitleLineSpacing"])
        )
        for line_index, line in enumerate(caption_lines):
            text_path = temp_dir / f"caption_{index:04d}_{line_index:02d}.txt"
            text_path.write_text(line, encoding="utf-8")
            filters.append(
                _drawtext_filter(
                    font_path=Path(style["subtitleFont"]),
                    text_path=text_path,
                    font_size=int(style["subtitleFontSize"]),
                    font_color=SUBTITLE_COLOR,
                    border_color=SUBTITLE_BORDER_COLOR,
                    border_width=4,
                    shadow_color="black@0.76",
                    shadow_x=3,
                    shadow_y=3,
                    line_spacing=int(style["subtitleLineSpacing"]),
                    x_expr="(w-text_w)/2",
                    y_expr=(
                        f"h-{subtitle_block_height}-{style['subtitleBottomMargin']}"
                        f"+{line_index * subtitle_step}"
                    ),
                    enable=f"between(t\\,{segment.start_ms / 1000:.3f}\\,{segment.end_ms / 1000:.3f})",
                )
            )

    return "[0:v]" + ",".join(filters) + "[vout]"


def _drawtext_filter(
    *,
    font_path: Path,
    text_path: Path,
    font_size: int,
    font_color: str,
    border_color: str,
    border_width: int,
    shadow_color: str,
    shadow_x: int,
    shadow_y: int,
    line_spacing: int,
    x_expr: str,
    y_expr: str,
    enable: str | None = None,
    box_color: str | None = None,
    box_border_width: int = 0,
) -> str:
    parts = [
        f"fontfile={_filter_value(font_path)}",
        f"textfile={_filter_value(text_path)}",
        "expansion=none",
        "text_shaping=1",
        f"fontsize={font_size}",
        f"fontcolor={font_color}",
        f"borderw={border_width}",
        f"bordercolor={border_color}",
        f"shadowcolor={shadow_color}",
        f"shadowx={shadow_x}",
        f"shadowy={shadow_y}",
        f"line_spacing={line_spacing}",
        f"x={x_expr}",
        f"y={y_expr}",
    ]
    if box_color:
        parts.extend(
            [
                "box=1",
                f"boxcolor={box_color}",
                f"boxborderw={box_border_width}",
            ]
        )
    if enable:
        parts.append(f"enable='{enable}'")
    return "drawtext=" + ":".join(parts)


def _filter_value(value: Path) -> str:
    raw = str(value)
    escaped = raw.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return f"'{escaped}'"


def _normalize_segments(segments: list[OverlaySegment]) -> list[OverlaySegment]:
    normalized: list[OverlaySegment] = []
    for segment in sorted(segments, key=lambda item: item.start_ms):
        text = _normalize_text(segment.text)
        start_ms = max(0, int(segment.start_ms))
        end_ms = max(start_ms + 250, int(segment.end_ms))
        if text and text != "[불명확]":
            normalized.append(OverlaySegment(start_ms=start_ms, end_ms=end_ms, text=text))
    return normalized


def _build_caption_segments(
    source_segments: list[OverlaySegment],
    *,
    max_chars_per_caption: int,
) -> list[OverlaySegment]:
    captions: list[OverlaySegment] = []
    for segment in source_segments:
        chunks = _split_caption_text(segment.text, max_chars=max_chars_per_caption)
        if not chunks:
            continue
        duration = max(1, segment.end_ms - segment.start_ms)
        weights = [max(1, _visible_length(chunk)) for chunk in chunks]
        total_weight = sum(weights)
        cursor = segment.start_ms
        for index, chunk in enumerate(chunks):
            if cursor >= segment.end_ms:
                break
            if index == len(chunks) - 1:
                end_ms = segment.end_ms
            else:
                end_ms = segment.start_ms + int(duration * sum(weights[: index + 1]) / total_weight)
            enough_time_for_minimums = segment.end_ms - cursor >= 900 * (len(chunks) - index)
            if end_ms - cursor < 900 and index != len(chunks) - 1 and enough_time_for_minimums:
                end_ms = min(segment.end_ms, cursor + 900)
            end_ms = min(segment.end_ms, max(cursor + 250, end_ms))
            captions.append(OverlaySegment(start_ms=cursor, end_ms=end_ms, text=chunk))
            cursor = end_ms
    return captions


def _split_caption_text(text: str, *, max_chars: int) -> list[str]:
    clean_text = _normalize_text(text)
    if not clean_text:
        return []

    tokens = clean_text.split()
    if len(tokens) <= 1:
        return _split_long_text(clean_text, max_chars)

    chunks: list[str] = []
    current = ""
    for token in tokens:
        candidate = f"{current} {token}".strip()
        if _visible_length(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
        if _visible_length(token) > max_chars:
            chunks.extend(_split_long_text(token, max_chars))
            current = ""
        else:
            current = token
    if current:
        chunks.append(current)
    return chunks


def _split_long_text(text: str, max_chars: int) -> list[str]:
    return [text[index : index + max_chars] for index in range(0, len(text), max_chars)]


def _wrap_text(text: str, max_chars_per_line: int) -> str:
    chunks = _split_caption_text(text, max_chars=max_chars_per_line)
    return "\n".join(chunks) if chunks else text


def _wrap_lines(text: str, max_chars_per_line: int) -> list[str]:
    chunks = _split_caption_text(text, max_chars=max_chars_per_line)
    return chunks or [str(text or "").strip()]


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _visible_length(text: str) -> int:
    return len(str(text or "").replace(" ", ""))


def _first_existing(paths: tuple[Path, ...]) -> Path:
    for path in paths:
        if path.exists():
            return path
    return paths[-1]


def _storage_warnings(storage: dict[str, Any]) -> list[str]:
    if not storage.get("uploadRequested"):
        return []
    if storage.get("uploaded"):
        return []
    reason = storage.get("error") or storage.get("skippedReason") or "unknown"
    return [f"storage_upload_not_completed:{str(reason)[:220]}"]


def _is_namo_mode(mode: str) -> bool:
    return str(mode or "").strip().lower().replace("_", "-") in {
        "namo",
        "namo-turn",
        "turn-detector",
    }


def _slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", value.strip())
    return slug.strip("-") or "answer"


def _clamp_int(value: int, min_value: int, max_value: int) -> int:
    if math.isnan(float(value)):
        return min_value
    return max(min_value, min(max_value, value))


def _failed_response(request: OverlayRenderRequest, reason: str) -> dict[str, Any]:
    return {
        "answerId": request.answer_id,
        "questionId": request.question_id,
        "question": request.question,
        "interviewContext": context_from_object(request),
        "inputMediaPath": request.media_path,
        "outputMediaPath": request.output_path,
        "transcript": request.transcript,
        "sourceSegments": [segment.to_dict() for segment in request.segments],
        "captionSegments": [],
        "style": {},
        "warnings": ["overlay_failed", reason[:500]],
        "meta": {
            "team": "담소",
            "app": "살아있는 회고록",
            "renderer": "ffmpeg_drawtext",
            "usedFallback": True,
            "fallbackReason": reason[:500],
        },
    }
