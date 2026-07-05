from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import contains_any, normalize_text, shorten_text, split_sentences
from source.summary.schema import QuoteExtractionRequest

EMOTIONAL_KEYWORDS = (
    "건강",
    "고맙",
    "사랑",
    "미안",
    "바라",
    "꿈",
    "기억",
    "가족",
    "행복",
    "편안",
    "소중",
    "잊",
    "웃",
)


def extract_representative_quotes(request: QuoteExtractionRequest) -> dict[str, Any]:
    transcript = normalize_text(request.transcript)
    if not transcript:
        return {
            "representativeQuote": "답변 영상에서 직접 확인해 주세요.",
            "quoteCandidates": [],
            "interviewContext": context_from_object(request),
            "warnings": ["empty_transcript"],
        }

    sentences = split_sentences(transcript)
    candidates = sorted(sentences, key=_score_sentence, reverse=True)
    selected = []
    for sentence in candidates:
        text = shorten_text(sentence, 92)
        if len(text) < 4:
            continue
        selected.append({"text": text, "reason": _reason_for_sentence(text)})
        if len(selected) >= 3:
            break

    if not selected:
        text = shorten_text(transcript, 92)
        selected = [{"text": text, "reason": "답변 원문에서 확인되는 핵심 문장"}]

    return {
        "representativeQuote": selected[0]["text"],
        "quoteCandidates": selected,
        "interviewContext": context_from_object(request),
    }


def _score_sentence(sentence: str) -> int:
    text = normalize_text(sentence)
    score = 0
    length = len(text)
    if 12 <= length <= 80:
        score += 5
    elif length <= 100:
        score += 2
    if contains_any(text, EMOTIONAL_KEYWORDS):
        score += 4
    if text.endswith(("다.", "요.", "어.", "지.", "야.", "네.")):
        score += 1
    return score


def _reason_for_sentence(sentence: str) -> str:
    if contains_any(sentence, ("건강", "바라", "응원")):
        return "가족에게 전하는 바람과 응원이 담긴 문장"
    if contains_any(sentence, ("고맙", "감사")):
        return "고마운 마음이 직접 드러난 문장"
    if contains_any(sentence, ("기억", "생각나", "잊")):
        return "답변에서 중심이 되는 기억을 담은 문장"
    if contains_any(sentence, ("꿈", "하고 싶", "되고 싶")):
        return "삶의 꿈과 선택이 드러난 문장"
    return "답변 원문에서 확인되는 핵심 문장"
