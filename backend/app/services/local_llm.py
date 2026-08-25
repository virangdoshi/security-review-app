"""Local / OpenAI-compatible LLM helpers (Ollama, LM Studio, etc.)."""

from __future__ import annotations

import ipaddress
import logging
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import aiohttp
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

SETTING_BASE_URL = "local_llm_base_url"
SETTING_MODEL = "local_llm_model"
# DB settings row key name, not a credential value.
SETTING_API_KEY = "local_llm_api_key"  # guardrails-disable-line

_ALLOWED_HOSTNAMES = frozenset(
    {
        "localhost",
        "host.docker.internal",
        "docker.for.mac.localhost",
        "docker.for.windows.localhost",
    }
)


def validate_local_llm_base_url(url: str) -> str:
    """
    Validate and normalize a local LLM base URL.
    Allows only http(s) to loopback, private RFC1918, or known docker hostnames.
    """
    if not url or not str(url).strip():
        raise ValueError("Base URL is required")
    raw = str(url).strip().rstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Base URL must use http or https")
    if not parsed.hostname:
        raise ValueError("Base URL must include a hostname")
    host = parsed.hostname.lower()
    if host in _ALLOWED_HOSTNAMES:
        return raw
    # Strip brackets for IPv6 literals
    host_for_ip = host.strip("[]")
    try:
        addr = ipaddress.ip_address(host_for_ip)
        if addr.is_loopback or addr.is_private or addr.is_link_local:
            return raw
        raise ValueError(
            "Base URL host must be loopback or a private network address"
        )
    except ValueError as e:
        if "must be loopback" in str(e) or "private network" in str(e):
            raise
        # Hostname that isn't an IP and isn't in allowlist
        raise ValueError(
            "Base URL host must be localhost, host.docker.internal, "
            "or a private/loopback IP"
        ) from e


def ollama_origin_from_base_url(base_url: str) -> str:
    """Strip trailing /v1 (and similar) so we can hit Ollama /api/tags."""
    parsed = urlparse(base_url.rstrip("/"))
    path = (parsed.path or "").rstrip("/")
    if path.endswith("/v1"):
        path = path[: -len("/v1")]
    origin = f"{parsed.scheme}://{parsed.netloc}{path}".rstrip("/")
    return origin or f"{parsed.scheme}://{parsed.netloc}"


def openai_compat_base_url(base_url: str) -> str:
    """Ensure base URL ends with /v1 for the OpenAI SDK."""
    u = base_url.rstrip("/")
    if u.endswith("/v1"):
        return u
    return f"{u}/v1"


async def list_local_models(
    base_url: str,
    api_key: str = "ollama",
    timeout_seconds: float = 15.0,
) -> Tuple[List[Dict[str, str]], Optional[str]]:
    """
    List models from a local harness.
    Prefers Ollama GET /api/tags; falls back to OpenAI-compatible models.list().
    Returns (models, error_message).
    """
    validate_local_llm_base_url(base_url)
    models: List[Dict[str, str]] = []
    tags_error: Optional[str] = None

    origin = ollama_origin_from_base_url(base_url)
    tags_url = f"{origin}/api/tags"
    try:
        timeout = aiohttp.ClientTimeout(total=timeout_seconds)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(tags_url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for m in data.get("models") or []:
                        name = m.get("name") or m.get("model")
                        if name:
                            models.append({"id": name, "name": name})
                    if models:
                        return models, None
                    tags_error = "Ollama returned no models (pull a model first)"
                else:
                    body = await resp.text()
                    tags_error = f"Ollama /api/tags HTTP {resp.status}: {body[:200]}"
    except Exception as e:
        tags_error = f"Ollama /api/tags failed: {e}"
        logger.debug("Ollama tags list failed: %s", e)

    try:
        client = AsyncOpenAI(
            api_key=api_key or "ollama",
            base_url=openai_compat_base_url(base_url),
            timeout=timeout_seconds,
        )
        listed = await client.models.list()
        for item in listed.data or []:
            mid = getattr(item, "id", None)
            if mid:
                models.append({"id": mid, "name": mid})
        if models:
            return models, None
        return [], tags_error or "No models returned from OpenAI-compatible /v1/models"
    except Exception as e:
        err = tags_error or f"models.list failed: {e}"
        logger.debug("OpenAI-compat model list failed: %s", e)
        return [], err


def resolve_local_llm_config(
    *,
    user_base_url: Optional[str] = None,
    user_model: Optional[str] = None,
    user_api_key: Optional[str] = None,
) -> Dict[str, Any]:
    """Merge user settings with env/settings defaults."""
    from app.config import get_settings

    s = get_settings()
    base_url = (user_base_url or s.local_llm_base_url or "").strip()
    model = (user_model or s.local_llm_model or "").strip()
    api_key = (user_api_key or s.local_llm_api_key or "ollama").strip() or "ollama"
    timeout = float(s.local_llm_timeout_seconds or 300)
    return {
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
        "timeout_seconds": timeout,
        "configured": bool(base_url and model),
    }


def apply_user_llm_settings(llm_service, db, user_id: str) -> None:
    """
    Apply per-user llm_provider + local LLM config onto an LLMService instance.
    Uses the authenticated user_id (not the legacy \"default\" settings row).
    """
    from app.database import UserSettingsTable

    cfg = resolve_local_llm_config(
        user_base_url=_setting_value(db, user_id, SETTING_BASE_URL),
        user_model=_setting_value(db, user_id, SETTING_MODEL),
        user_api_key=_setting_value(db, user_id, SETTING_API_KEY),
    )
    if cfg["configured"] and hasattr(llm_service, "configure_local"):
        llm_service.configure_local(
            base_url=cfg["base_url"],
            model=cfg["model"],
            api_key=cfg["api_key"],
        )

    row = (
        db.query(UserSettingsTable)
        .filter(
            UserSettingsTable.user_id == user_id,
            UserSettingsTable.setting_key == "llm_provider",
        )
        .first()
    )
    if not row or not row.setting_value:
        return
    chosen = row.setting_value.strip().lower()
    if chosen not in ("openai", "anthropic", "gemini", "local"):
        return
    has_client = (
        (chosen == "openai" and llm_service.openai_client)
        or (chosen == "anthropic" and llm_service.anthropic_client)
        or (chosen == "gemini" and llm_service.gemini_client)
        or (chosen == "local" and llm_service.local_client and llm_service.local_model)
    )
    if has_client:
        llm_service.default_provider = chosen


def _setting_value(db, user_id: str, key: str) -> Optional[str]:
    from app.database import UserSettingsTable

    row = (
        db.query(UserSettingsTable)
        .filter(
            UserSettingsTable.user_id == user_id,
            UserSettingsTable.setting_key == key,
        )
        .first()
    )
    return row.setting_value if row else None
