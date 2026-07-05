from __future__ import annotations

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class InterviewContextPayload(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    send_user: str = Field(
        ...,
        validation_alias=AliasChoices("send_user", "sendUser", "senderUser", "senderName"),
        examples=["최대현"],
    )
    send_role: str = Field(
        ...,
        validation_alias=AliasChoices("send_role", "sendRole", "senderRole"),
        examples=["둘째 아들"],
    )
    question: str = Field(..., examples=["자녀에게 들었던 말이나 행동 중 기억에 남는 가장 고마웠던 순간은 언제였나요?"])
    receive_user: str = Field(
        ...,
        validation_alias=AliasChoices(
            "receive_user",
            "receiveUser",
            "receiverUser",
            "recipientUser",
            "recipientName",
        ),
        examples=["최기섭"],
    )
    receive_role: str = Field(
        ...,
        validation_alias=AliasChoices("receive_role", "receiveRole", "recipientRole"),
        examples=["아버지"],
    )

    def context_dict(self) -> dict[str, str]:
        return {
            "send_user": self.send_user,
            "send_role": self.send_role,
            "question": self.question,
            "receive_user": self.receive_user,
            "receive_role": self.receive_role,
        }

    @property
    def context_relationship_label(self) -> str:
        return self.receive_role or self.receive_user or "가족"

    @property
    def context_speaker_hint(self) -> str:
        if self.receive_user and self.receive_role:
            return f"{self.receive_user}({self.receive_role})"
        return self.receive_role or self.receive_user or "가족"
