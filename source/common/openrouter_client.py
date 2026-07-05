from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any


def load_ai_env() -> None:
    """Load /ai/.env without requiring a rebuilt container."""
    ai_root = Path(__file__).resolve().parents[2]
    env_path = ai_root / ".env"

    try:
        from dotenv import load_dotenv
    except ImportError:
        _load_env_file(env_path)
        return

    load_dotenv(env_path, override=False)


def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class OpenRouterConfig:
    model: str = "nvidia/nemotron-3-ultra-550b-a55b:free"
    temperature: float = 1.2
    max_tokens: int = 700
    site_url: str = "http://localhost:8000"
    app_title: str = "Damso Living Memoir"

    @classmethod
    def from_env(cls) -> "OpenRouterConfig":
        load_ai_env()
        return cls(
            model=os.getenv("OPENROUTER_MODEL", cls.model),
            temperature=float(os.getenv("OPENROUTER_TEMPERATURE", cls.temperature)),
            max_tokens=int(os.getenv("OPENROUTER_MAX_TOKENS", cls.max_tokens)),
            site_url=os.getenv("OPENROUTER_SITE_URL", cls.site_url),
            app_title=os.getenv("OPENROUTER_APP_TITLE", cls.app_title),
        )


def create_openrouter_client() -> Any:
    load_ai_env()
    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEy")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY is not set.")

    try:
        from openai import OpenAI
    except ImportError:
        return _RawOpenRouterClient(api_key)

    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=api_key,
    )


class _RawOpenRouterClient:
    def __init__(self, api_key: str) -> None:
        self.chat = SimpleNamespace(completions=_RawChatCompletions(api_key))


class _RawChatCompletions:
    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def create(self, **kwargs: Any) -> Any:
        extra_headers = kwargs.pop("extra_headers", {}) or {}
        payload = json.dumps(kwargs, ensure_ascii=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            **extra_headers,
        }
        request = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=payload,
            headers=headers,
            method="POST",
        )

        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"OpenRouter HTTP {exc.code}: {detail[:500]}") from exc

        data = json.loads(raw)
        choices = []
        for choice in data.get("choices", []):
            message = choice.get("message", {})
            choices.append(SimpleNamespace(message=SimpleNamespace(content=message.get("content"))))

        return SimpleNamespace(choices=choices, model=data.get("model"))
