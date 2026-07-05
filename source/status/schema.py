from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class ProcessingStatusRequest:
    job_id: str
    question: str = ""
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    status: str | None = None
    completed_steps: list[str] = field(default_factory=list)
    failed_step: str | None = None
    review_required: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProcessingStatusRequest":
        context = InterviewContext.from_dict(data)
        steps = data.get("completedSteps", data.get("completed_steps", []))
        return cls(
            job_id=str(data.get("jobId", "")).strip() or "job_unknown",
            question=context.question,
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            status=str(data.get("status", "")).strip() or None,
            completed_steps=[str(step).strip() for step in steps if str(step).strip()]
            if isinstance(steps, list)
            else [],
            failed_step=str(data.get("failedStep", "")).strip() or None,
            review_required=bool(data.get("reviewRequired", False)),
        )
