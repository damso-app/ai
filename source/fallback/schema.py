from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class FallbackRequest:
    job_id: str
    failed_step: str
    question: str = ""
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    has_transcript: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FallbackRequest":
        context = InterviewContext.from_dict(data)
        return cls(
            job_id=str(data.get("jobId", "")).strip() or "job_unknown",
            failed_step=str(data.get("failedStep", "")).strip() or "unknown",
            question=context.question,
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            has_transcript=bool(data.get("hasTranscript", False)),
        )
