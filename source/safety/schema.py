from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class SafetyReviewRequest:
    question: str
    transcript: str
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    share_target: str = "family"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SafetyReviewRequest":
        context = InterviewContext.from_dict(data)
        return cls(
            question=context.question,
            transcript=str(data.get("transcript", "")).strip(),
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            share_target=str(data.get("shareTarget", "family")).strip() or "family",
        )
