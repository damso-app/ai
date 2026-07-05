from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class InterviewContext:
    send_user: str = "사용자"
    send_role: str = "가족"
    question: str = ""
    receive_user: str = "가족"
    receive_role: str = "가족"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InterviewContext":
        return cls(
            send_user=_pick(data, "send_user", "sendUser", "senderUser", "senderName")
            or "사용자",
            send_role=_pick(data, "send_role", "sendRole", "senderRole", "sender_role")
            or "가족",
            question=_pick(data, "question"),
            receive_user=_pick(
                data,
                "receive_user",
                "receiveUser",
                "receiverUser",
                "recipientUser",
                "recipientName",
            )
            or "가족",
            receive_role=_pick(data, "receive_role", "receiveRole", "recipientRole", "recipient_role")
            or "가족",
        )

    @property
    def relationship_label(self) -> str:
        return self.receive_role or self.receive_user or "가족"

    @property
    def speaker_hint(self) -> str:
        if self.receive_user and self.receive_role:
            return f"{self.receive_user}({self.receive_role})"
        return self.receive_role or self.receive_user or "가족"

    def to_dict(self) -> dict[str, str]:
        return {
            "send_user": self.send_user,
            "send_role": self.send_role,
            "question": self.question,
            "receive_user": self.receive_user,
            "receive_role": self.receive_role,
        }


def context_from_object(value: Any) -> dict[str, str]:
    return {
        "send_user": str(getattr(value, "send_user", "") or "사용자"),
        "send_role": str(getattr(value, "send_role", "") or "가족"),
        "question": str(getattr(value, "question", "") or ""),
        "receive_user": str(getattr(value, "receive_user", "") or "가족"),
        "receive_role": str(getattr(value, "receive_role", "") or "가족"),
    }


def _pick(data: dict[str, Any], *keys: str) -> str:
    for key in keys:
        if key in data and data[key] is not None:
            value = str(data[key]).strip()
            if value:
                return value
    return ""
