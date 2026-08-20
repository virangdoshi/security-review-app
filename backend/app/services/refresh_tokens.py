"""Optional Redis-backed refresh tokens (enable via ENABLE_REFRESH_TOKENS)."""

from __future__ import annotations

import logging
import secrets
from typing import Optional

logger = logging.getLogger(__name__)

_REFRESH_PREFIX = "refresh:"


def _redis():
    from app.config import get_settings

    s = get_settings()
    if not s.enable_refresh_tokens:
        return None
    try:
        import redis

        return redis.from_url(s.redis_url, socket_connect_timeout=1, decode_responses=True)
    except Exception as exc:
        logger.debug("refresh redis unavailable: %s", exc)
        return None


def mint_refresh_token(user_id: str) -> Optional[str]:
    """Store a refresh token in Redis; return opaque token or None if disabled/unavailable."""
    from app.config import get_settings

    s = get_settings()
    client = _redis()
    if client is None:
        return None
    token = secrets.token_urlsafe(48)
    key = f"{_REFRESH_PREFIX}{token}"
    ttl = max(60, int(s.refresh_token_expire_days) * 86400)
    try:
        client.setex(key, ttl, user_id)
        return token
    except Exception as exc:
        logger.warning("refresh mint failed: %s", exc)
        return None


def resolve_refresh_token(token: str) -> Optional[str]:
    """Return user_id for a valid refresh token, else None."""
    if not token:
        return None
    client = _redis()
    if client is None:
        return None
    try:
        return client.get(f"{_REFRESH_PREFIX}{token}")
    except Exception as exc:
        logger.warning("refresh resolve failed: %s", exc)
        return None


def revoke_refresh_token(token: str) -> None:
    client = _redis()
    if client is None or not token:
        return
    try:
        client.delete(f"{_REFRESH_PREFIX}{token}")
    except Exception as exc:
        logger.debug("refresh revoke failed: %s", exc)


def rotate_refresh_token(old_token: str, user_id: str) -> Optional[str]:
    """Revoke old token and mint a new one (rotation on refresh)."""
    revoke_refresh_token(old_token)
    return mint_refresh_token(user_id)
