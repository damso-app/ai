from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Literal

from source.overlay.schema import OverlaySegment

AI_ROOT = Path(__file__).resolve().parents[2]
HF_CACHE_DIR = AI_ROOT / "source" / "models" / "huggingface"
SegmentationMode = Literal["none", "pyannote", "namo-turn"]

_NAMO_DETECTOR: Any | None = None


def prewarm_segmentation_model(mode: str) -> dict[str, Any]:
    normalized_mode = _normalize_mode(mode)
    if normalized_mode == "namo-turn":
        _load_namo_turn_detector()
        return {
            "segmentationMode": "namo-turn",
            "segmentationProvider": "videosdk-live/Namo-Turn-Detector-v1-Multilingual",
            "prewarmed": True,
        }
    return {
        "segmentationMode": normalized_mode,
        "prewarmed": False,
    }


def build_segmented_captions(
    source_segments: list[OverlaySegment],
    *,
    media_path: Path,
    mode: str,
    max_chars_per_caption: int,
) -> tuple[list[OverlaySegment], dict[str, Any], list[str]]:
    normalized_mode = _normalize_mode(mode)
    if normalized_mode == "pyannote":
        return _build_pyannote_captions(
            source_segments,
            media_path=media_path,
            max_chars_per_caption=max_chars_per_caption,
        )
    if normalized_mode == "namo-turn":
        return _build_namo_turn_captions(
            source_segments,
            max_chars_per_caption=max_chars_per_caption,
        )

    return (
        _build_weighted_captions(source_segments, max_chars_per_caption=max_chars_per_caption),
        {"segmentationMode": "none"},
        [],
    )


def _build_pyannote_captions(
    source_segments: list[OverlaySegment],
    *,
    media_path: Path,
    max_chars_per_caption: int,
) -> tuple[list[OverlaySegment], dict[str, Any], list[str]]:
    try:
        speech_regions = _run_pyannote_vad(media_path)
    except Exception as exc:
        captions = _build_weighted_captions(
            source_segments,
            max_chars_per_caption=max_chars_per_caption,
        )
        return (
            captions,
            {
                "segmentationMode": "pyannote",
                "segmentationProvider": "pyannote/segmentation-3.0",
                "usedFallback": True,
            },
            [f"pyannote_failed:{type(exc).__name__}:{str(exc)[:220]}"],
        )

    captions: list[OverlaySegment] = []
    for segment in source_segments:
        chunks = _split_caption_text(segment.text, max_chars=max_chars_per_caption)
        if not chunks:
            continue
        intervals = _speech_intervals_for_segment(segment, speech_regions)
        if not intervals:
            intervals = [(segment.start_ms, segment.end_ms)]
        intervals = _fit_interval_count(intervals, len(chunks), segment.start_ms, segment.end_ms)
        for chunk, (start_ms, end_ms) in zip(chunks, intervals):
            captions.append(
                OverlaySegment(
                    start_ms=max(segment.start_ms, start_ms),
                    end_ms=min(segment.end_ms, max(start_ms + 250, end_ms)),
                    text=chunk,
                )
            )

    return (
        captions or _build_weighted_captions(source_segments, max_chars_per_caption=max_chars_per_caption),
        {
            "segmentationMode": "pyannote",
            "segmentationProvider": "pyannote/segmentation-3.0",
            "speechRegionCount": len(speech_regions),
        },
        [],
    )


def _build_namo_turn_captions(
    source_segments: list[OverlaySegment],
    *,
    max_chars_per_caption: int,
) -> tuple[list[OverlaySegment], dict[str, Any], list[str]]:
    try:
        detector = _load_namo_turn_detector()
    except Exception as exc:
        captions = _build_weighted_captions(
            source_segments,
            max_chars_per_caption=max_chars_per_caption,
        )
        return (
            captions,
            {
                "segmentationMode": "namo-turn",
                "segmentationProvider": "videosdk-live/Namo-Turn-Detector-v1-Multilingual",
                "usedFallback": True,
            },
            [f"namo_turn_failed:{type(exc).__name__}:{str(exc)[:220]}"],
        )

    grouped_segments: list[OverlaySegment] = []
    confidence_values: list[float] = []
    max_group_chars = max(10, int(max_chars_per_caption * 1.25))
    micro_chars = max(6, int(max_chars_per_caption * 0.58))

    for segment in source_segments:
        micro_chunks = _split_caption_text(segment.text, max_chars=micro_chars)
        if not micro_chunks:
            continue
        groups: list[str] = []
        current = ""
        for chunk in micro_chunks:
            candidate = f"{current} {chunk}".strip()
            label, confidence = detector.predict(candidate)
            confidence_values.append(confidence)
            if current and (_visible_length(candidate) > max_group_chars or (label == 1 and confidence >= 0.62)):
                groups.append(current)
                current = chunk
            else:
                current = candidate
        if current:
            groups.append(current)
        groups = _merge_short_groups(groups, min_chars=6, max_chars=max_group_chars)

        grouped_segments.extend(
            _allocate_text_groups_to_segment(segment, groups)
        )

    captions = _build_weighted_captions(
        grouped_segments or source_segments,
        max_chars_per_caption=max_chars_per_caption,
    )
    captions = _merge_short_caption_segments(captions, min_chars=3)
    return (
        captions,
        {
            "segmentationMode": "namo-turn",
            "segmentationProvider": "videosdk-live/Namo-Turn-Detector-v1-Multilingual",
            "avgTurnConfidence": round(sum(confidence_values) / len(confidence_values), 3)
            if confidence_values
            else None,
        },
        [],
    )


def _run_pyannote_vad(media_path: Path) -> list[tuple[int, int]]:
    token = (
        os.getenv("PYANNOTE_AUTH_TOKEN")
        or os.getenv("HF_TOKEN")
        or os.getenv("HUGGINGFACE_TOKEN")
        or os.getenv("HUGGING_FACE_HUB_TOKEN")
    )
    if not token:
        raise RuntimeError("Hugging Face token is missing.")

    from pyannote.audio import Model
    from pyannote.audio.pipelines import VoiceActivityDetection

    HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="damso_pyannote_") as temp_dir:
        wav_path = Path(temp_dir) / "audio.wav"
        _extract_wav(media_path, wav_path)
        model = Model.from_pretrained(
            "pyannote/segmentation-3.0",
            use_auth_token=token,
            cache_dir=str(HF_CACHE_DIR),
        )
        if model is None:
            raise RuntimeError(
                "pyannote/segmentation-3.0 access failed. Accept the model conditions on Hugging Face."
            )
        pipeline = VoiceActivityDetection(segmentation=model)
        pipeline.instantiate(
            {
                "min_duration_on": 0.08,
                "min_duration_off": 0.18,
            }
        )
        annotation = pipeline(str(wav_path))

    regions: list[tuple[int, int]] = []
    for speech_turn, _, _ in annotation.itertracks(yield_label=True):
        start_ms = int(max(0.0, float(speech_turn.start)) * 1000)
        end_ms = int(max(float(speech_turn.start), float(speech_turn.end)) * 1000)
        if end_ms - start_ms >= 120:
            regions.append((start_ms, end_ms))
    return _merge_intervals(regions, max_gap_ms=220)


def _load_namo_turn_detector() -> Any:
    global _NAMO_DETECTOR
    if _NAMO_DETECTOR is None:
        _NAMO_DETECTOR = _NamoTurnDetector()
    return _NAMO_DETECTOR


class _NamoTurnDetector:
    def __init__(self, repo_id: str = "videosdk-live/Namo-Turn-Detector-v1-Multilingual") -> None:
        import numpy as np
        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from transformers import AutoTokenizer

        HF_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._np = np
        model_path = hf_hub_download(
            repo_id=repo_id,
            filename="model_quant.onnx",
            cache_dir=str(HF_CACHE_DIR),
        )
        self.tokenizer = AutoTokenizer.from_pretrained(
            repo_id,
            cache_dir=str(HF_CACHE_DIR),
        )
        self.session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
        self.max_length = 8192

    def predict(self, text: str) -> tuple[int, float]:
        inputs = self.tokenizer(
            text,
            truncation=True,
            max_length=self.max_length,
            return_tensors="np",
        )
        outputs = self.session.run(
            None,
            {
                "input_ids": inputs["input_ids"],
                "attention_mask": inputs["attention_mask"],
            },
        )
        probabilities = self._softmax(outputs[0][0])
        label = int(self._np.argmax(probabilities))
        confidence = float(self._np.max(probabilities))
        return label, confidence

    def _softmax(self, values: Any) -> Any:
        exp_values = self._np.exp(values - self._np.max(values, keepdims=True))
        return exp_values / self._np.sum(exp_values, keepdims=True)


def _extract_wav(media_path: Path, wav_path: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(media_path),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-vn",
            str(wav_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def _speech_intervals_for_segment(
    segment: OverlaySegment,
    speech_regions: list[tuple[int, int]],
) -> list[tuple[int, int]]:
    intervals: list[tuple[int, int]] = []
    for start_ms, end_ms in speech_regions:
        clipped_start = max(segment.start_ms, start_ms)
        clipped_end = min(segment.end_ms, end_ms)
        if clipped_end - clipped_start >= 120:
            intervals.append((clipped_start, clipped_end))
    return _merge_intervals(intervals, max_gap_ms=180)


def _fit_interval_count(
    intervals: list[tuple[int, int]],
    target_count: int,
    fallback_start_ms: int,
    fallback_end_ms: int,
) -> list[tuple[int, int]]:
    if target_count <= 0:
        return []
    if not intervals:
        intervals = [(fallback_start_ms, fallback_end_ms)]

    fitted = list(intervals)
    while len(fitted) < target_count:
        longest_index = max(range(len(fitted)), key=lambda index: fitted[index][1] - fitted[index][0])
        start_ms, end_ms = fitted.pop(longest_index)
        middle_ms = start_ms + max(250, int((end_ms - start_ms) / 2))
        if middle_ms >= end_ms:
            fitted.insert(longest_index, (start_ms, end_ms))
            break
        fitted.insert(longest_index, (middle_ms, end_ms))
        fitted.insert(longest_index, (start_ms, middle_ms))

    while len(fitted) > target_count:
        shortest_gap_index = min(
            range(len(fitted) - 1),
            key=lambda index: max(0, fitted[index + 1][0] - fitted[index][1]),
        )
        merged = (fitted[shortest_gap_index][0], fitted[shortest_gap_index + 1][1])
        fitted = fitted[:shortest_gap_index] + [merged] + fitted[shortest_gap_index + 2 :]

    return fitted[:target_count]


def _allocate_text_groups_to_segment(
    segment: OverlaySegment,
    groups: list[str],
) -> list[OverlaySegment]:
    if not groups:
        return []
    duration = max(1, segment.end_ms - segment.start_ms)
    weights = [max(1, _visible_length(group)) for group in groups]
    total_weight = sum(weights)
    allocated: list[OverlaySegment] = []
    cursor = segment.start_ms
    for index, group in enumerate(groups):
        if index == len(groups) - 1:
            end_ms = segment.end_ms
        else:
            end_ms = segment.start_ms + int(duration * sum(weights[: index + 1]) / total_weight)
        end_ms = min(segment.end_ms, max(cursor + 250, end_ms))
        allocated.append(OverlaySegment(start_ms=cursor, end_ms=end_ms, text=group))
        cursor = end_ms
    return allocated


def _merge_short_groups(groups: list[str], *, min_chars: int, max_chars: int) -> list[str]:
    if len(groups) <= 1:
        return groups

    merged: list[str] = []
    index = 0
    while index < len(groups):
        group = groups[index]
        if _visible_length(group) < min_chars and index + 1 < len(groups):
            merged.append(f"{group} {groups[index + 1]}".strip())
            index += 2
            continue
        if _visible_length(group) < min_chars and merged:
            merged[-1] = f"{merged[-1]} {group}".strip()
        else:
            merged.append(group)
        index += 1
    return merged


def _merge_short_caption_segments(
    captions: list[OverlaySegment],
    *,
    min_chars: int,
) -> list[OverlaySegment]:
    if len(captions) <= 1:
        return captions

    merged: list[OverlaySegment] = []
    index = 0
    while index < len(captions):
        caption = captions[index]
        if _visible_length(caption.text) < min_chars and index + 1 < len(captions):
            next_caption = captions[index + 1]
            merged.append(
                OverlaySegment(
                    start_ms=caption.start_ms,
                    end_ms=next_caption.end_ms,
                    text=f"{caption.text} {next_caption.text}".strip(),
                )
            )
            index += 2
            continue
        if _visible_length(caption.text) < min_chars and merged:
            previous = merged[-1]
            merged[-1] = OverlaySegment(
                start_ms=previous.start_ms,
                end_ms=caption.end_ms,
                text=f"{previous.text} {caption.text}".strip(),
            )
        else:
            merged.append(caption)
        index += 1
    return merged


def _build_weighted_captions(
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
            enough_time_for_minimums = segment.end_ms - cursor >= 820 * (len(chunks) - index)
            if end_ms - cursor < 820 and index != len(chunks) - 1 and enough_time_for_minimums:
                end_ms = min(segment.end_ms, cursor + 820)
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
        return [clean_text[index : index + max_chars] for index in range(0, len(clean_text), max_chars)]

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
            chunks.extend(token[index : index + max_chars] for index in range(0, len(token), max_chars))
            current = ""
        else:
            current = token
    if current:
        chunks.append(current)
    return chunks


def _merge_intervals(intervals: list[tuple[int, int]], *, max_gap_ms: int) -> list[tuple[int, int]]:
    if not intervals:
        return []
    ordered = sorted(intervals)
    merged = [ordered[0]]
    for start_ms, end_ms in ordered[1:]:
        previous_start, previous_end = merged[-1]
        if start_ms - previous_end <= max_gap_ms:
            merged[-1] = (previous_start, max(previous_end, end_ms))
        else:
            merged.append((start_ms, end_ms))
    return merged


def _normalize_mode(mode: str) -> SegmentationMode:
    normalized = str(mode or "none").strip().lower().replace("_", "-")
    if normalized in {"pyannote", "pyannote-vad", "segmentation-3.0"}:
        return "pyannote"
    if normalized in {"namo", "namo-turn", "turn-detector"}:
        return "namo-turn"
    return "none"


def _normalize_text(text: str) -> str:
    import re

    return re.sub(r"\s+", " ", str(text or "")).strip()


def _visible_length(text: str) -> int:
    return len(str(text or "").replace(" ", ""))
