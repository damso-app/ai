from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from source.common.interview_context import InterviewContext


@dataclass(frozen=True)
class OverlaySegment:
    start_ms: int
    end_ms: int
    text: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OverlaySegment":
        return cls(
            start_ms=int(data.get("startMs", data.get("start_ms", 0)) or 0),
            end_ms=int(data.get("endMs", data.get("end_ms", 0)) or 0),
            text=str(data.get("text", "")).strip(),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "startMs": self.start_ms,
            "endMs": self.end_ms,
            "text": self.text,
        }


@dataclass(frozen=True)
class OverlayRenderRequest:
    answer_id: str
    question_id: str
    media_path: str
    question: str
    send_user: str = "사용자"
    send_role: str = "가족"
    receive_user: str = "가족"
    receive_role: str = "가족"
    output_path: str | None = None
    transcript: str = ""
    segments: list[OverlaySegment] = field(default_factory=list)
    language: str = "ko"
    speaker_hint: str | None = None
    segmentation_mode: str = "namo-turn"
    upload_to_storage: bool = False
    storage_provider: str | None = None
    storage_bucket: str | None = None
    storage_prefix: str | None = None
    storage_object_name: str | None = None
    storage_public_base_url: str | None = None
    require_storage_upload: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "OverlayRenderRequest":
        context = InterviewContext.from_dict(data)
        raw_segments = data.get("segments") or []
        return cls(
            answer_id=str(data.get("answerId", "")).strip() or "ans_unknown",
            question_id=str(data.get("questionId", "")).strip() or "q_unknown",
            media_path=str(data.get("mediaPath", "")).strip(),
            question=context.question,
            send_user=context.send_user,
            send_role=context.send_role,
            receive_user=context.receive_user,
            receive_role=context.receive_role,
            output_path=(
                str(data.get("outputPath", "")).strip()
                if data.get("outputPath") is not None
                else None
            ),
            transcript=str(data.get("transcript", "")).strip(),
            segments=[
                OverlaySegment.from_dict(item)
                for item in raw_segments
                if isinstance(item, dict)
            ],
            language=str(data.get("language", "ko")).strip() or "ko",
            speaker_hint=(
                str(data.get("speakerHint", "")).strip()
                if data.get("speakerHint") is not None
                else context.speaker_hint
            ),
            segmentation_mode=str(data.get("segmentationMode", "namo-turn")).strip() or "namo-turn",
            upload_to_storage=bool(data.get("uploadToStorage", False)),
            storage_provider=_optional_str(data.get("storageProvider")),
            storage_bucket=_optional_str(data.get("storageBucket")),
            storage_prefix=_optional_str(data.get("storagePrefix")),
            storage_object_name=_optional_str(data.get("storageObjectName")),
            storage_public_base_url=_optional_str(data.get("storagePublicBaseUrl")),
            require_storage_upload=bool(data.get("requireStorageUpload", False)),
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


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
