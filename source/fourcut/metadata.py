from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import contains_any, format_duration_label, shorten_text
from source.fourcut.schema import FourCutEntry, FourCutMetadataRequest


def generate_fourcut_metadata(request: FourCutMetadataRequest) -> dict[str, Any]:
    review_required = bool(request.safety.get("reviewRequired", False))
    family_label = request.family_label or "우리 가족"

    clips = [
        _entry_to_clip(index + 1, entry)
        for index, entry in enumerate(request.entries[:4])
    ]

    if review_required:
        title = "공유 전 확인이 필요한 회고록"
        share_description = "민감한 내용이 있을 수 있어 가족 확인 후 공유해 주세요."
    else:
        title = "공유할 영상 회고록"
        share_description = "질문마다 한 컷씩 담긴 가족 기록입니다."

    return {
        "fourCutTitle": title,
        "shareTitle": f"{shorten_text(family_label, 18)}의 영상 회고록",
        "shareDescription": share_description,
        "clips": clips,
        "shareRecommended": not review_required,
        "interviewContext": context_from_object(request),
    }


def _entry_to_clip(slot: int, entry: FourCutEntry) -> dict[str, Any]:
    question = shorten_text(entry.question or "가족에게 남긴 질문", 42)
    quote = shorten_text(entry.quote or "답변 영상에서 직접 확인해 주세요.", 54)
    return {
        "slot": slot,
        "question": question,
        "quote": quote,
        "durationLabel": format_duration_label(entry.duration_ms),
        "thumbnailTone": _thumbnail_tone(f"{question} {quote}"),
    }


def _thumbnail_tone(text: str) -> str:
    if contains_any(text, ("그립", "보고 싶", "생각나", "추억")):
        return "nostalgic"
    if contains_any(text, ("건강", "응원", "바라", "고맙", "사랑", "행복")):
        return "warm"
    if contains_any(text, ("미안", "후회", "아쉬", "상실")):
        return "calm"
    return "natural"
