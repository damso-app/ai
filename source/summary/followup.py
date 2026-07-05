from __future__ import annotations

from typing import Any

from source.common.interview_context import context_from_object
from source.common.text_utils import contains_any, normalize_text, unique_preserve_order
from source.summary.schema import FollowUpQuestionRequest


def generate_follow_up_questions(request: FollowUpQuestionRequest) -> dict[str, Any]:
    transcript = normalize_text(request.transcript)
    question = normalize_text(request.question)
    is_sensitive = bool(request.sensitivity_flags)

    if not transcript:
        return {
            "followUpQuestions": [
                "방금 답변에서 가장 먼저 떠오른 장면을 조금 더 들려주실 수 있나요?"
            ],
            "interviewContext": context_from_object(request),
            "warnings": ["empty_transcript"],
        }

    candidates: list[str] = []
    text = f"{question} {transcript}"
    if is_sensitive:
        candidates.extend(
            [
                "괜찮으시다면 그 이야기를 어디까지 기록하고 싶은지 말씀해 주실래요?",
                "그때 마음을 떠올릴 때 지금 가장 먼저 드는 생각은 무엇인가요?",
            ]
        )
    elif contains_any(text, ("꿈", "되고 싶", "하고 싶", "포기")):
        candidates.extend(
            [
                "그 꿈을 처음 품게 된 계기는 무엇이었나요?",
                "지금 돌아보면 그 시절의 나에게 어떤 말을 해주고 싶으세요?",
            ]
        )
    elif contains_any(text, ("밥", "식사", "가족", "모이")):
        candidates.extend(
            [
                "그때 함께 있던 가족들의 모습은 어떻게 기억나세요?",
                "그 시간을 떠올리면 가장 먼저 생각나는 말이나 냄새가 있나요?",
            ]
        )
    elif contains_any(text, ("건강", "아프", "병원")):
        candidates.extend(
            [
                "건강을 생각할 때 가족에게 가장 부탁하고 싶은 것은 무엇인가요?",
                "요즘 몸과 마음이 편안해지는 순간은 언제인가요?",
            ]
        )
    elif contains_any(text, ("고맙", "감사", "미안")):
        candidates.extend(
            [
                "그 마음을 전하고 싶은 사람이 있다면 누구인가요?",
                "그때 하지 못했던 말을 지금 전한다면 어떻게 말하고 싶으세요?",
            ]
        )
    else:
        candidates.extend(
            [
                "그 이야기를 떠올리면 가장 선명한 장면은 무엇인가요?",
                "그때의 마음을 한마디로 표현하면 어떤 말이 어울릴까요?",
                "가족에게 이 이야기를 어떻게 기억해 주면 좋겠나요?",
            ]
        )

    return {
        "followUpQuestions": unique_preserve_order(candidates)[:3],
        "interviewContext": context_from_object(request),
    }
