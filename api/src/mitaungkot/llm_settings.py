"""Language-model provider chosen by the root account: catalogue, encrypted key storage, connection test.

The model only words an answer the engine has already decided; the harness re-checks every word. Choosing
a provider therefore changes the prose, never the decision. Keys are encrypted at rest with a key derived
from ``MITA_SECRET_KEY`` and are never returned by the API (only the last four characters).
"""

from __future__ import annotations

import base64
import hashlib
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from .config import get_settings
from .db import AppSetting
from .harness.models import OpenAICompatModel

KEY = "llm"


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    base_url: str
    models: tuple[str, ...]
    needs_key: bool = True
    note: str = ""


# OpenAI-compatible chat endpoints. Model names are suggestions; the field accepts any model the provider offers.
PROVIDERS: tuple[Provider, ...] = (
    Provider("openai", "OpenAI", "https://api.openai.com/v1", ("gpt-4o-mini", "gpt-4o")),
    Provider("anthropic", "Anthropic (Claude)", "https://api.anthropic.com/v1", ("claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"),
             note="Uses Anthropic's OpenAI-compatible endpoint."),
    Provider("google", "Google (Gemini)", "https://generativelanguage.googleapis.com/v1beta/openai", ("gemini-2.0-flash", "gemini-1.5-pro")),
    Provider("mistral", "Mistral", "https://api.mistral.ai/v1", ("mistral-small-latest", "mistral-large-latest")),
    Provider("groq", "Groq", "https://api.groq.com/openai/v1", ("llama-3.3-70b-versatile",)),
    Provider("openrouter", "OpenRouter", "https://openrouter.ai/api/v1", ("openai/gpt-4o-mini", "anthropic/claude-3.5-haiku")),
    Provider("together", "Together AI", "https://api.together.xyz/v1", ("meta-llama/Llama-3.3-70B-Instruct-Turbo",)),
    Provider("deepseek", "DeepSeek", "https://api.deepseek.com/v1", ("deepseek-chat",)),
    Provider("xai", "xAI (Grok)", "https://api.x.ai/v1", ("grok-2-latest",)),
    Provider("nvidia", "NVIDIA NIM", "https://integrate.api.nvidia.com/v1", ("meta/llama-3.3-70b-instruct",)),
    Provider("ollama", "Ollama (this computer)", "http://localhost:11434/v1", ("llama3.2",), needs_key=False),
    Provider("custom", "Other OpenAI-compatible", "", (), note="Any server that speaks /chat/completions."),
)
BY_ID = {p.id: p for p in PROVIDERS}


def _fernet() -> Fernet:
    digest = hashlib.sha256(("mita-llm-key|" + get_settings().secret_key).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return ""  # the secret key changed: the stored key is unreadable and must be entered again


def mask(key: str) -> str:
    return "" if not key else "…" + key[-4:] if len(key) > 8 else "…"


def valid_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _headers(provider: str, api_key: str) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    if provider == "anthropic":
        headers.update({"x-api-key": api_key, "anthropic-version": "2023-06-01"})
    return headers


def extra_headers(provider: str, api_key: str) -> dict[str, str]:
    return {k: v for k, v in _headers(provider, api_key).items() if k != "Authorization"}


def load(session: Session) -> dict[str, Any] | None:
    row = session.get(AppSetting, KEY)
    return dict(row.value) if row else None


def public_view(config: dict[str, Any] | None) -> dict[str, Any]:
    if not config:
        return {"configured": False, "source": "none"}
    key = decrypt(config.get("api_key", "")) if config.get("api_key") else ""
    return {
        "configured": True, "source": "database", "provider": config["provider"], "base_url": config["base_url"],
        "model": config["model"], "api_key_hint": mask(key), "has_key": bool(key),
        "tested_at": config.get("tested_at"), "test_ok": config.get("test_ok"), "test_message": config.get("test_message"),
    }


def runtime_model(config: dict[str, Any], fallbacks: tuple[str, ...] = ()) -> OpenAICompatModel | None:
    key = decrypt(config.get("api_key", "")) if config.get("api_key") else ""
    provider = BY_ID.get(config["provider"])
    if not config.get("base_url") or not config.get("model") or (provider and provider.needs_key and not key):
        return None
    return OpenAICompatModel(config["base_url"], key, config["model"], extra_headers=extra_headers(config["provider"], key), fallbacks=fallbacks)


def test_connection(provider: str, base_url: str, api_key: str, model: str, client: httpx.Client | None = None) -> dict[str, Any]:
    """List the provider's models, then send one tiny chat message. Never raises; reports what happened."""
    if not valid_url(base_url):
        return {"ok": False, "message": "The address must start with http:// or https://", "models": []}
    base = base_url.rstrip("/")
    own = client is None
    http = client or httpx.Client(timeout=20.0)
    started = time.monotonic()
    models: list[str] = []
    try:
        headers = _headers(provider, api_key)
        listing = http.get(f"{base}/models", headers=headers)
        if listing.status_code in (401, 403):
            return {"ok": False, "message": f"The provider rejected the key (HTTP {listing.status_code}).", "models": []}
        if listing.status_code == 200:
            data = listing.json().get("data", [])
            models = sorted(str(m.get("id", "")).removeprefix("models/") for m in data if isinstance(m, dict))[:200]
        chat = http.post(
            f"{base}/chat/completions", headers=headers,
            json={"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": "Reply with the single word: ok"}]},
        )
        elapsed = round((time.monotonic() - started) * 1000)
        if chat.status_code == 200:
            return {"ok": True, "message": f"Connected. The model answered in {elapsed} ms.", "models": models}
        detail = ""
        try:
            body = chat.json()
            err = body.get("error", body)
            detail = err.get("message", "") if isinstance(err, dict) else str(err)
        except ValueError:
            detail = chat.text[:160]
        return {"ok": False, "message": f"The server replied HTTP {chat.status_code}. {detail[:200]}".strip(), "models": models}
    except httpx.HTTPError as exc:
        return {"ok": False, "message": f"Could not reach the server: {type(exc).__name__}.", "models": models}
    finally:
        if own:
            http.close()
