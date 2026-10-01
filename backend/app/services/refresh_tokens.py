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
    """Atomically consume the old refresh token and mint a replacement.

    Uses GETDEL (or a GET+DELETE pipeline) so concurrent refreshes cannot both
    succeed with the same old token. If minting the new token fails after the
    old one was consumed, the old key is restored so the session is not orphaned.
    """
    from app.config import get_settings

    if not old_token or not user_id:
        return None

    s = get_settings()
    client = _redis()
    if client is None:
        return None

    key = f"{_REFRESH_PREFIX}{old_token}"
    ttl = max(60, int(s.refresh_token_expire_days) * 86400)

    try:
        stored_uid = None
        getdel = getattr(client, "getdel", None)
        if callable(getdel):
            stored_uid = getdel(key)
        else:
            pipe = client.pipeline(True)
            pipe.get(key)
            pipe.delete(key)
            stored_uid, _deleted = pipe.execute()

        if not stored_uid or stored_uid != user_id:
            return None

        new_token = secrets.token_urlsafe(48)
        try:
            client.setex(f"{_REFRESH_PREFIX}{new_token}", ttl, user_id)
            return new_token
        except Exception as mint_exc:
            # Restore the consumed token so the client can retry.
            try:
                client.setex(key, ttl, user_id)
            except Exception as restore_exc:
                logger.error(
                    "refresh rotate mint failed and restore failed: mint=%s restore=%s",
                    mint_exc,
                    restore_exc,
                )
            else:
                logger.warning("refresh mint failed after consume; restored old token: %s", mint_exc)
            return None
    except Exception as exc:
        logger.warning("refresh rotate failed: %s", exc)
        return None
