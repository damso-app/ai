from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AiJobRequest:
    answer_id: str
    question_id: str
    question: str
    send_user: str
    send_role: str
    receive_user: str
    receive_role: str
    job_id: str | None = None
    media_path: str | None = None
    media_url: str | None = None
    media_storage_key: str | None = None
    edited_video_upload_url: str | None = None
    edited_video_upload_method: str = "PUT"
    edited_video_content_type: str = "video/mp4"
    process_edited_video: bool | None = None
    require_edited_video_upload: bool = False
    segmentation_mode: str = "namo-turn"
    media_duration_seconds: float | None = None
    estimated_processing_seconds: float | None = None
    timeout_seconds: float | None = None
    trace_id: str | None = None
    language: str = "ko"
    speaker_hint: str | None = None
    provider_mode: str = "auto"
    model_name: str | None = None
    openrouter_model: str | None = None
    device: str | None = None
    compute_type: str | None = None
    beam_size: int = 5
    vad_filter: bool = True
    include_downstream: bool = True
    use_mock: bool = False
    family_label: str = "담소 가족"
    share_target: str = "family"
    callback_url: str | None = None
    callback_token: str | None = None

    @property
    def interview_context(self) -> dict[str, str]:
        return {
            "send_user": self.send_user,
            "send_role": self.send_role,
            "question": self.question,
            "receive_user": self.receive_user,
            "receive_role": self.receive_role,
        }

    @property
    def media_source(self) -> str:
        return self.media_url or self.media_path or self.media_storage_key or ""
