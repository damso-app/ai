from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class DiarySummaryRequest:
    question: str
    transcript: str
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    relationship_label: str = "가족"
    recorded_at: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DiarySummaryRequest":
        context = InterviewContext.from_dict(data)
        relationship_label = (
            str(data.get("relationshipLabel", data.get("relationship_label", ""))).strip()
            or context.relationship_label
        )
        return cls(
            question=context.question,
            transcript=str(data.get("transcript", "")).strip(),
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            relationship_label=relationship_label,
            recorded_at=(
                str(data.get("recordedAt", "")).strip()
                if data.get("recordedAt") is not None
                else None
            ),
        )


@dataclass(frozen=True)
class QuoteExtractionRequest:
    question: str
    transcript: str
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QuoteExtractionRequest":
        context = InterviewContext.from_dict(data)
        return cls(
            question=context.question,
            transcript=str(data.get("transcript", "")).strip(),
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
        )


@dataclass(frozen=True)
class FollowUpQuestionRequest:
    question: str
    transcript: str
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    sensitivity_flags: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FollowUpQuestionRequest":
        context = InterviewContext.from_dict(data)
        flags = data.get("sensitivityFlags", [])
        return cls(
            question=context.question,
            transcript=str(data.get("transcript", "")).strip(),
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            sensitivity_flags=flags if isinstance(flags, list) else [],
        )
