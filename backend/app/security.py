"""Small, safe security helpers used across the application.

Password hashing and verification live in ``app.services.user_service`` and
use bcrypt directly. JWT issuance / decoding lives in ``app.routers.auth``.
This module is intentionally tiny — blacklist-based "sanitizers" and
home-rolled SHA-256 password hashing have been removed because they were
actively harmful (false sense of assurance, fast hash not suited for
passwords).
"""

from __future__ import annotations

import logging
import os
import re
import secrets
from datetime import datetime, timezone
from typing import Optional

import jwt
from jwt import PyJWTError

logger = logging.getLogger(__name__)


def generate_secure_token(length: int = 32) -> str:
    """Generate a cryptographically secure URL-safe random token."""
    return secrets.token_urlsafe(length)


def validate_token(
    token: str,
    secret_key: str,
    algorithm: str = "HS256",
    *,
    audience: str | None = None,
    issuer: str | None = None,
) -> Optional[dict]:
    """Decode and validate a JWT; return payload on success, None on failure."""
    try:
        kwargs = {"algorithms": [algorithm]}
        if audience:
            kwargs["audience"] = audience
        if issuer:
            kwargs["issuer"] = issuer
        return jwt.decode(token, secret_key, **kwargs)
    except PyJWTError as exc:
        logger.debug("JWT validation failed: %s", exc)
        return None


_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def validate_email(email: str) -> bool:
    """Basic email format check (not a liveness check)."""
    return bool(email) and bool(_EMAIL_RE.match(email))


def validate_api_key_format(api_key: str, provider: str) -> bool:
    """Very loose sanity check for API key shape per provider."""
    if not api_key or len(api_key) < 10:
        return False
    provider_norm = (provider or "").lower()
    if provider_norm == "openai":
        return api_key.startswith("sk-") and len(api_key) >= 20
    if provider_norm == "anthropic":
        return api_key.startswith("sk-ant-") and len(api_key) >= 20
    return len(api_key) >= 10


def rate_limit_key(identifier: str) -> str:
    """Generate a cache key for per-hour rate limiting buckets."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H")
    return f"rate_limit:{identifier}:{timestamp}"


def is_safe_redirect_url(url: str) -> bool:
    """Return True if ``url`` is a safe redirect target.

    Accepts only relative URLs on the same origin (``/foo``) or URLs whose
    host matches an entry in ``ALLOWED_REDIRECT_DOMAINS``. Callers must never
    redirect to user-controlled absolute URLs without going through this
    check.
    """
    if not url:
        return False
    if url.startswith("/") and not url.startswith("//"):
        return True
    allowed = [
        d.strip()
        for d in os.getenv("ALLOWED_REDIRECT_DOMAINS", "").split(",")
        if d.strip()
    ]
    for domain in allowed:
        if url.startswith(f"https://{domain}") or url.startswith(f"http://{domain}"):
            return True
    return False


def get_client_ip(request) -> str:
    """Get the best-effort client IP for logging / rate limiting.

    We trust ``X-Forwarded-For`` only if present; production deployments must
    sit behind a reverse proxy that strips untrusted forwarded headers.
    """
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    return request.client.host if request.client else "unknown"
