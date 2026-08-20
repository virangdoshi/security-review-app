"""Shared outbound HTTP helpers: timeouts, retries, simple circuit breaker."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Any

import aiohttp

from app.config import get_settings

logger = logging.getLogger(__name__)


class CircuitOpenError(RuntimeError):
    """Raised when the circuit breaker is open."""


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, timeout: float = 60.0):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time: float | None = None
        self.state = "CLOSED"  # CLOSED, OPEN, HALF_OPEN

    def allow(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN":
            if self.last_failure_time and (time.time() - self.last_failure_time) >= self.timeout:
                self.state = "HALF_OPEN"
                return True
            return False
        return True  # HALF_OPEN: probe

    def record_success(self) -> None:
        self.failure_count = 0
        self.state = "CLOSED"

    def record_failure(self) -> None:
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = "OPEN"


_default_breaker = CircuitBreaker()


async def request_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json: Any = None,
    params: dict[str, Any] | None = None,
    auth: aiohttp.BasicAuth | None = None,
    breaker: CircuitBreaker | None = None,
    max_retries: int | None = None,
) -> dict[str, Any]:
    """GET/POST JSON with connect/read timeouts, retry+jitter, and circuit breaker."""
    settings = get_settings()
    retries = settings.http_max_retries if max_retries is None else max_retries
    cb = breaker or _default_breaker
    timeout = aiohttp.ClientTimeout(
        sock_connect=settings.http_connect_timeout,
        total=settings.http_connect_timeout + settings.http_read_timeout,
    )

    last_exc: BaseException | None = None
    for attempt in range(retries + 1):
        if not cb.allow():
            raise CircuitOpenError(f"Circuit open for outbound HTTP ({url})")
        try:
            async with (
                aiohttp.ClientSession(timeout=timeout) as session,
                session.request(
                    method.upper(),
                    url,
                    headers=headers,
                    json=json,
                    params=params,
                    auth=auth,
                ) as resp,
            ):
                body: Any
                try:
                    body = await resp.json(content_type=None)
                except (aiohttp.ContentTypeError, ValueError, TypeError):
                    body = {"raw": await resp.text()}
                if resp.status >= 500:
                    raise aiohttp.ClientResponseError(
                        resp.request_info,
                        resp.history,
                        status=resp.status,
                        message=str(body),
                    )
                if resp.status >= 400:
                    return {"_status": resp.status, "_error": body}
                cb.record_success()
                if isinstance(body, dict):
                    return body
                return {"data": body}
        except CircuitOpenError:
            raise
        except Exception as exc:  # noqa: BLE001 — retry transient outbound failures
            last_exc = exc
            cb.record_failure()
            if attempt >= retries:
                break
            delay = min(0.1 * (2**attempt), 2.0) + random.uniform(0, 0.1)
            logger.warning(
                "HTTP %s %s failed (attempt %s/%s): %s; retry in %.2fs",
                method,
                url,
                attempt + 1,
                retries + 1,
                exc,
                delay,
            )
            await asyncio.sleep(delay)

    assert last_exc is not None
    raise last_exc
