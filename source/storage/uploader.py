from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from source.storage.schema import StorageUploadConfig, StorageUploadResult

AI_ROOT = Path(__file__).resolve().parents[2]


def upload_media_file(
    media_path: str | Path,
    config: StorageUploadConfig,
    *,
    answer_id: str,
    question_id: str,
    metadata: dict[str, str] | None = None,
) -> StorageUploadResult:
    path = Path(media_path)
    if not config.enabled:
        return StorageUploadResult(
            upload_requested=False,
            uploaded=False,
            provider=config.provider,
            skipped_reason="uploadToStorage is false.",
        )
    if not path.exists():
        return _not_uploaded(config, f"media file not found: {path}")

    provider = config.provider.strip().lower()
    object_name = config.object_name or _build_object_name(
        prefix=config.prefix,
        answer_id=answer_id,
        question_id=question_id,
        suffix=path.suffix or ".mp4",
    )

    if provider in {"gcs", "google-cloud-storage"}:
        return _upload_to_gcs(
            path,
            config,
            object_name=object_name,
            metadata=metadata or {},
        )
    if provider == "local":
        return _upload_to_local(path, config, object_name=object_name)

    return _not_uploaded(config, f"unsupported storage provider: {config.provider}")


def _upload_to_gcs(
    path: Path,
    config: StorageUploadConfig,
    *,
    object_name: str,
    metadata: dict[str, str],
) -> StorageUploadResult:
    if not config.bucket:
        return _not_uploaded(
            config,
            "GCS bucket is not configured. Set DAMSO_GCS_BUCKET or storageBucket.",
            object_name=object_name,
        )

    try:
        from google.cloud import storage  # type: ignore[import-not-found]
    except Exception as exc:
        return _not_uploaded(
            config,
            "google-cloud-storage is not installed.",
            object_name=object_name,
            error=f"{type(exc).__name__}: {str(exc)[:180]}",
        )

    try:
        client = storage.Client()
        bucket = client.bucket(config.bucket)
        blob = bucket.blob(object_name)
        if metadata:
            blob.metadata = _sanitize_metadata(metadata)
        blob.upload_from_filename(str(path), content_type=config.content_type)
    except Exception as exc:
        return _not_uploaded(
            config,
            "GCS upload failed.",
            object_name=object_name,
            error=f"{type(exc).__name__}: {str(exc)[:240]}",
        )

    storage_uri = f"gs://{config.bucket}/{object_name}"
    media_url = _build_public_url(config.public_base_url, object_name) or storage_uri
    return StorageUploadResult(
        upload_requested=True,
        uploaded=True,
        provider="gcs",
        bucket=config.bucket,
        object_name=object_name,
        storage_key=object_name,
        storage_uri=storage_uri,
        media_url=media_url,
    )


def _upload_to_local(
    path: Path,
    config: StorageUploadConfig,
    *,
    object_name: str,
) -> StorageUploadResult:
    root = Path(os.getenv("DAMSO_LOCAL_STORAGE_DIR") or AI_ROOT / "tmp" / "object-storage")
    if not root.is_absolute():
        root = AI_ROOT / root
    target = (root / object_name).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)

    storage_uri = f"file://{target}"
    media_url = _build_public_url(config.public_base_url, object_name) or storage_uri
    return StorageUploadResult(
        upload_requested=True,
        uploaded=True,
        provider="local",
        object_name=object_name,
        storage_key=object_name,
        storage_uri=storage_uri,
        media_url=media_url,
    )


def _not_uploaded(
    config: StorageUploadConfig,
    reason: str,
    *,
    object_name: str | None = None,
    error: str | None = None,
) -> StorageUploadResult:
    if config.require_upload:
        error = error or reason
    return StorageUploadResult(
        upload_requested=True,
        uploaded=False,
        provider=config.provider,
        bucket=config.bucket,
        object_name=object_name,
        storage_key=object_name,
        skipped_reason=reason,
        error=error,
    )


def _build_object_name(*, prefix: str, answer_id: str, question_id: str, suffix: str) -> str:
    now = datetime.now(timezone.utc)
    date_prefix = now.strftime("%Y/%m/%d")
    stem = "-".join(
        item for item in (_slugify(answer_id), _slugify(question_id), uuid.uuid4().hex[:10]) if item
    )
    normalized_prefix = "/".join(part.strip("/") for part in (prefix, date_prefix) if part.strip("/"))
    return f"{normalized_prefix}/{stem}{suffix}"


def _build_public_url(public_base_url: str | None, object_name: str) -> str | None:
    if not public_base_url:
        return None
    return f"{public_base_url.rstrip('/')}/{object_name.lstrip('/')}"


def _sanitize_metadata(metadata: dict[str, str]) -> dict[str, str]:
    safe: dict[str, str] = {}
    for key, value in metadata.items():
        key = _slugify(key).replace("-", "_")[:64]
        value = str(value)[:256]
        if key and value:
            safe[key] = value
    return safe


def _slugify(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() else "-" for ch in str(value).strip())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned[:80] or "item"
