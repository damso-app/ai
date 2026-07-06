from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class StorageUploadConfig:
    enabled: bool = False
    provider: str = "gcs"
    bucket: str | None = None
    prefix: str = "damso-ai/overlays"
    object_name: str | None = None
    public_base_url: str | None = None
    content_type: str = "video/mp4"
    require_upload: bool = False

    @classmethod
    def from_env(
        cls,
        *,
        enabled: bool = False,
        provider: str | None = None,
        bucket: str | None = None,
        prefix: str | None = None,
        object_name: str | None = None,
        public_base_url: str | None = None,
        content_type: str | None = None,
        require_upload: bool = False,
    ) -> "StorageUploadConfig":
        selected_provider = provider or os.getenv("DAMSO_STORAGE_PROVIDER") or "gcs"
        if selected_provider in {"gcs", "google-cloud-storage"}:
            env_bucket = os.getenv("DAMSO_GCS_BUCKET")
            env_prefix = os.getenv("DAMSO_GCS_PREFIX")
            env_public_base_url = os.getenv("DAMSO_GCS_PUBLIC_BASE_URL")
        elif selected_provider == "local":
            env_bucket = None
            env_prefix = os.getenv("DAMSO_LOCAL_STORAGE_PREFIX")
            env_public_base_url = os.getenv("DAMSO_LOCAL_STORAGE_PUBLIC_BASE_URL")
        else:
            env_bucket = None
            env_prefix = None
            env_public_base_url = None

        return cls(
            enabled=enabled,
            provider=selected_provider,
            bucket=_clean(bucket) or _clean(env_bucket),
            prefix=_clean(prefix) or _clean(env_prefix) or "damso-ai/overlays",
            object_name=_clean(object_name),
            public_base_url=_clean(public_base_url) or _clean(env_public_base_url),
            content_type=_clean(content_type) or "video/mp4",
            require_upload=bool(require_upload),
        )


@dataclass(frozen=True)
class StorageUploadResult:
    upload_requested: bool
    uploaded: bool
    provider: str
    bucket: str | None = None
    object_name: str | None = None
    storage_key: str | None = None
    storage_uri: str | None = None
    media_url: str | None = None
    skipped_reason: str | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "uploadRequested": self.upload_requested,
            "uploaded": self.uploaded,
            "provider": self.provider,
            "bucket": self.bucket,
            "objectName": self.object_name,
            "storageKey": self.storage_key,
            "storageUri": self.storage_uri,
            "mediaUrl": self.media_url,
            "skippedReason": self.skipped_reason,
            "error": self.error,
        }


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = str(value).strip().strip('"').strip("'")
    return value or None
