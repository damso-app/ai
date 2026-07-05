from __future__ import annotations

import re
from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import normalize_text, unique_preserve_order
from source.keyword.schema import EmotionTagRequest

TAG_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("고마움", ("고맙", "감사")),
    ("응원", ("응원", "바라", "잘됐", "건강")),
    ("사랑", ("사랑", "아끼", "소중")),
    ("그리움", ("그립", "생각나", "떠올", "보고 싶")),
    ("미안함", ("미안", "사과")),
    ("후회", ("후회", "아쉬", "못했", "포기")),
    ("평온함", ("편안", "조용", "평온", "쉬")),
    ("따뜻함", ("웃", "행복", "좋았", "따뜻")),
    ("가족", ("가족", "엄마", "아빠", "아들", "딸", "손주")),
)

KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("건강", ("건강", "아프", "병원")),
    ("가족 시간", ("가족", "밥", "식사", "모이")),
    ("꿈", ("꿈", "되고 싶", "하고 싶")),
    ("어린 시절", ("어릴", "어렸", "젊었")),
    ("감사", ("고맙", "감사")),
    ("응원", ("응원", "바라")),
    ("추억", ("기억", "추억", "생각나")),
)


def generate_emotion_tags(request: EmotionTagRequest) -> dict[str, Any]:
    text = normalize_text(f"{request.question} {request.transcript}")
    if not normalize_text(request.transcript):
        return {
            "emotionTags": ["기록"],
            "keywordCandidates": [],
            "interviewContext": context_from_object(request),
            "warnings": ["empty_transcript"],
        }

    tags = [
        tag
        for tag, keywords in TAG_RULES
        if any(keyword in text for keyword in keywords)
    ]
    keywords = [
        keyword
        for keyword, triggers in KEYWORD_RULES
        if any(trigger in text for trigger in triggers)
    ]
    keywords.extend(_extract_simple_keywords(text))

    normalized_tags = unique_preserve_order(tags)
    if not normalized_tags:
        normalized_tags = ["담담함", "기록"]

    return {
        "emotionTags": normalized_tags[:4],
        "keywordCandidates": unique_preserve_order(keywords)[:5],
        "interviewContext": context_from_object(request),
    }


def _extract_simple_keywords(text: str) -> list[str]:
    candidates = []
    for pattern in (r"[가-힣]{2,8} 기억", r"[가-힣]{2,8} 시간", r"[가-힣]{2,8} 마음"):
        candidates.extend(match.group(0) for match in re.finditer(pattern, text))
    return candidates
