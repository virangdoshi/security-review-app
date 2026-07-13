"""Runtime configuration helpers for development vs production deployments."""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)


def environment() -> str:
    return os.getenv("ENVIRONMENT", "development").lower()


def is_production_like() -> bool:
    """True for production, staging, or any restricted deployment."""
    return environment() in ("production", "prod", "staging")


def validate_production_settings() -> None:
    """
    Fail fast on insecure settings when ENVIRONMENT is production-like.
    Call once during application startup.
    """
    if not is_production_like():
        return
    if os.getenv("DEBUG", "false").lower() == "true":
        logger.warning(
            "DEBUG=true while ENVIRONMENT is production-like — disable DEBUG in real deployments."
        )
    secret = os.getenv("SECRET_KEY", "")
    if len(secret) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set and at least 32 characters when "
            "ENVIRONMENT is production, prod, or staging."
        )


def trusted_host_list() -> list[str]:
    """
    Hostnames for TrustedHostMiddleware.

    In production-like mode, only ALLOWED_HOSTS are used unless
    TRUSTED_HOST_ALLOW_ALL=true (emergency only).
    In development, '*' is appended so local and tunnel hostnames work.
    """
    raw = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1")
    hosts = [h.strip() for h in raw.split(",") if h.strip()]
    allow_all = os.getenv("TRUSTED_HOST_ALLOW_ALL", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    if allow_all:
        return hosts + ["*"]
    if not is_production_like():
        return hosts + ["*"]
    return hosts
