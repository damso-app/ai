from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class QuestionRecommendationRequest:
    send_user: str
    send_role: str
    question: str
    receive_user: str
    receive_role: str
    conversation: str
    existing_questions: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "QuestionRecommendationRequest":
        context = InterviewContext.from_dict(data)
        return cls(
            send_user=context.send_user,
            send_role=context.send_role,
            question=context.question,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            conversation=str(data.get("conversation", "")).strip(),
            existing_questions=_string_list(data.get("existingQuestions", data.get("existing_questions", []))),
        )

    def trimmed_conversation(self, limit: int = 1200) -> str:
        text = self.conversation.strip()
        return text[:limit]

    @property
    def sender_role(self) -> str:
        return self.send_role

    @property
    def recipient_role(self) -> str:
        return self.receive_role

    @property
    def relationship_label(self) -> str:
        return self.receive_role or self.receive_user or "가족"

    @property
    def interview_context(self) -> dict[str, str]:
        return InterviewContext(
            send_user=self.send_user,
            send_role=self.send_role,
            question=self.question,
            receive_user=self.receive_user,
            receive_role=self.receive_role,
        ).to_dict()


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]
