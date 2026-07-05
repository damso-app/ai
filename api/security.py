from __future__ import annotations

import os
import secrets
from collections.abc import Awaitable, Callable

from fastapi import Request
from fastapi.responses import JSONResponse, Response


PUBLIC_PATHS = {
    "/health",
    "/api/v1/ai/health",
}


def configured_api_key() -> str | None:
    key = os.getenv("DAMSO_AI_API_KEY") or os.getenv("gateway_auth_token")
    if key is None:
        return None
    key = key.strip().strip('"').strip("'")
    return key or None


async def require_damso_api_key(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    if not request.url.path.startswith("/api/v1/ai"):
        return await call_next(request)
    if request.url.path in PUBLIC_PATHS:
        return await call_next(request)

    expected_key = configured_api_key()
    if expected_key is None:
        return await call_next(request)

    provided_key = _extract_api_key(request)
    if provided_key and secrets.compare_digest(provided_key, expected_key):
        return await call_next(request)

    return JSONResponse(
        status_code=401,
        content={
            "detail": "Missing or invalid DAMSO AI API key.",
            "requiredHeaders": ["Authorization: Bearer <token>", "X-Damso-AI-Key: <token>"],
        },
    )


def _extract_api_key(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()

    for header_name in ("x-damso-ai-key", "x-api-key"):
        value = request.headers.get(header_name)
        if value:
            return value.strip()
    return None
