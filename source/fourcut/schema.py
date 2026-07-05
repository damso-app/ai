from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class FourCutEntry:
    question: str
    quote: str
    duration_ms: int = 0


@dataclass(frozen=True)
class FourCutMetadataRequest:
    family_label: str
    question: str = ""
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    entries: list[FourCutEntry] = field(default_factory=list)
    safety: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FourCutMetadataRequest":
        context = InterviewContext.from_dict(data)
        entries = []
        for item in data.get("entries", []):
            if not isinstance(item, dict):
                continue
            entries.append(
                FourCutEntry(
                    question=str(item.get("question", "")).strip(),
                    quote=str(item.get("quote", "")).strip(),
                    duration_ms=int(item.get("durationMs", 0) or 0),
                )
            )
        safety = data.get("safety", {})
        return cls(
            family_label=str(data.get("familyLabel", "우리 가족")).strip() or "우리 가족",
            question=context.question,
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            entries=entries,
            safety=safety if isinstance(safety, dict) else {},
        )
