from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class SttRequest:
    answer_id: str
    question_id: str
    media_path: str
    question: str = ""
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    language: str = "ko"
    speaker_hint: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SttRequest":
        context = InterviewContext.from_dict(data)
        return cls(
            answer_id=str(data.get("answerId", "")).strip() or "ans_unknown",
            question_id=str(data.get("questionId", "")).strip() or "q_unknown",
            media_path=str(data.get("mediaPath", "")).strip(),
            question=context.question,
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            language=str(data.get("language", "ko")).strip() or "ko",
            speaker_hint=(
                str(data.get("speakerHint", "")).strip()
                if data.get("speakerHint") is not None
                else context.speaker_hint
            ),
        )

    @property
    def interview_context(self) -> dict[str, str]:
        return InterviewContext(
            send_user=self.send_user,
            send_role=self.send_role,
            question=self.question,
            receive_user=self.receive_user,
            receive_role=self.receive_role,
        ).to_dict()
