from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import contains_any, normalize_text, shorten_text, split_sentences
from source.summary.schema import DiarySummaryRequest


def generate_diary_summary(request: DiarySummaryRequest) -> dict[str, Any]:
    transcript = normalize_text(request.transcript)
    question = normalize_text(request.question)
    relationship = request.relationship_label or "가족"

    if not transcript:
        return {
            "diaryTitle": "영상 답변이 저장되었어요.",
            "oneLineSummary": "AI 요약을 완료하지 못했습니다. 답변 원문을 확인해 주세요.",
            "diaryBody": "답변 원문이 없어 다이어리 초안을 만들지 않았습니다. STT를 다시 실행한 뒤 요약을 생성해 주세요.",
            "sourceGrounded": False,
            "interviewContext": context_from_object(request),
            "warnings": ["empty_transcript"],
        }

    sentences = split_sentences(transcript)
    first_sentence = shorten_text(sentences[0], 90)
    title = _build_title(question, relationship, transcript)
    one_line = _build_one_line(relationship, first_sentence)
    body = _build_body(question, relationship, sentences)

    return {
        "diaryTitle": title,
        "oneLineSummary": one_line,
        "diaryBody": body,
        "sourceGrounded": True,
        "interviewContext": context_from_object(request),
    }


def _build_title(question: str, relationship: str, transcript: str) -> str:
    if contains_any(question, ("남기고", "전하고", "하고 싶은 말")):
        return f"{relationship}가 남긴 말"
    if contains_any(question + transcript, ("꿈", "하고 싶", "되고 싶")):
        return f"{relationship}의 꿈에 대한 이야기"
    if contains_any(question + transcript, ("기억", "생각나", "떠올")):
        return f"{relationship}가 떠올린 가족 기억"
    if contains_any(question + transcript, ("고맙", "감사")):
        return f"{relationship}의 고마운 마음"
    if contains_any(question + transcript, ("건강", "응원", "바라는")):
        return f"{relationship}의 응원"
    return f"{relationship}의 답변 기록"


def _build_one_line(relationship: str, first_sentence: str) -> str:
    core = shorten_text(first_sentence, 54)
    return shorten_text(f"{relationship}가 '{core}'라고 전한 답변입니다.", 86)


def _build_body(question: str, relationship: str, sentences: list[str]) -> str:
    selected = " ".join(shorten_text(sentence, 95) for sentence in sentences[:3])
    if question:
        return (
            f"'{shorten_text(question, 60)}'라는 질문에 대해 {relationship}는 "
            f"{selected} 이라고 답했습니다. 원문에 담긴 표현을 바탕으로 정리한 공유 전 초안입니다."
        )
    return f"{relationship}의 답변에는 {selected} 이라는 내용이 담겨 있습니다. 원문 기반으로 정리한 초안입니다."
