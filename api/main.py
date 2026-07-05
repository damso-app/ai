from __future__ import annotations

import os

from fastapi import FastAPI

from api.security import require_damso_api_key
from api.endpoints.fallback import router as fallback_router
from api.endpoints.followup import router as followup_router
from api.endpoints.fourcut import router as fourcut_router
from api.endpoints.jobs import router as jobs_router
from api.endpoints.keywords import router as keywords_router
from api.endpoints.overlay import router as overlay_router
from api.endpoints.questions import router as questions_router
from api.endpoints.quotes import router as quotes_router
from api.endpoints.safety import router as safety_router
from api.endpoints.status import router as status_router
from api.endpoints.stt import router as stt_router
from api.endpoints.summary import router as summary_router
from source.jobs import start_job_workers, stop_job_workers

app = FastAPI(
    title="담소 AI API",
    description="살아있는 회고록 AI 기능 확인용 endpoint",
    version="0.1.0",
)

API_V1_AI_PREFIX = "/api/v1/ai"


app.middleware("http")(require_damso_api_key)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "damso-ai"}


@app.get(f"{API_V1_AI_PREFIX}/health", tags=["health"])
def api_health_check() -> dict[str, str]:
    return {"status": "ok", "service": "damso-ai", "apiVersion": "v1"}


@app.on_event("startup")
def startup_ai_workers() -> None:
    if _start_embedded_worker():
        start_job_workers()


@app.on_event("shutdown")
def shutdown_ai_workers() -> None:
    if _start_embedded_worker():
        stop_job_workers()


def _start_embedded_worker() -> bool:
    value = os.getenv("DAMSO_AI_START_EMBEDDED_WORKER", "true").strip().lower()
    return value not in {"0", "false", "no", "off"}


app.include_router(questions_router, prefix=f"{API_V1_AI_PREFIX}/questions", tags=["AI-001 Questions"])
app.include_router(stt_router, prefix=f"{API_V1_AI_PREFIX}/stt", tags=["AI-002 STT"])
app.include_router(summary_router, prefix=f"{API_V1_AI_PREFIX}/summary", tags=["AI-003 Summary"])
app.include_router(quotes_router, prefix=f"{API_V1_AI_PREFIX}/quotes", tags=["AI-004 Quotes"])
app.include_router(keywords_router, prefix=f"{API_V1_AI_PREFIX}/keywords", tags=["AI-005 Emotion Tags"])
app.include_router(followup_router, prefix=f"{API_V1_AI_PREFIX}/questions", tags=["AI-006 Follow-up"])
app.include_router(safety_router, prefix=f"{API_V1_AI_PREFIX}/safety", tags=["AI-007 Safety"])
app.include_router(status_router, prefix=f"{API_V1_AI_PREFIX}/status", tags=["AI-008 Status"])
app.include_router(jobs_router, prefix=f"{API_V1_AI_PREFIX}/jobs", tags=["AI-008 Jobs"])
app.include_router(fourcut_router, prefix=f"{API_V1_AI_PREFIX}/fourcut", tags=["AI-009 Four-Cut"])
app.include_router(fallback_router, prefix=f"{API_V1_AI_PREFIX}/fallback", tags=["AI-010 Fallback"])
app.include_router(overlay_router, prefix=f"{API_V1_AI_PREFIX}/overlay", tags=["AI-011 Overlay"])
