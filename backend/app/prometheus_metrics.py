"""Prometheus metrics endpoint (process + request counters)."""

from __future__ import annotations

import hmac
import time
from collections.abc import Callable

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings

router = APIRouter()

_REQ_COUNT: dict[str, int] = {}
_REQ_ERRORS: dict[str, int] = {}
_REQ_LATENCY_SUM: dict[str, float] = {}
_LOGIN_OK = 0
_LOGIN_FAIL = 0


def record_login(success: bool) -> None:
    global _LOGIN_OK, _LOGIN_FAIL
    if success:
        _LOGIN_OK += 1
    else:
        _LOGIN_FAIL += 1


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        route = request.url.path
        key = f"{request.method}:{route}"
        _REQ_COUNT[key] = _REQ_COUNT.get(key, 0) + 1
        _REQ_LATENCY_SUM[key] = _REQ_LATENCY_SUM.get(key, 0.0) + elapsed
        if response.status_code >= 500:
            _REQ_ERRORS[key] = _REQ_ERRORS.get(key, 0) + 1
        return response


def _authorize_metrics(request: Request) -> None:
    """In production-like envs, require Authorization: Bearer <METRICS_TOKEN>."""
    settings = get_settings()
    if not settings.is_production_like:
        return
    token = (settings.metrics_token or "").strip()
    if not token:
        raise HTTPException(
            status_code=404,
            detail="Metrics endpoint disabled (set METRICS_TOKEN to enable scrapes)",
        )
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing metrics bearer token")
    provided = auth[7:].strip()
    if not hmac.compare_digest(provided, token):
        raise HTTPException(status_code=401, detail="Invalid metrics bearer token")


@router.get("/metrics")
async def prometheus_metrics(request: Request) -> Response:
    _authorize_metrics(request)
    lines = [
        "# HELP http_requests_total Total HTTP requests",
        "# TYPE http_requests_total counter",
    ]
    for key, count in sorted(_REQ_COUNT.items()):
        method, path = key.split(":", 1)
        lines.append(
            f'http_requests_total{{method="{method}",path="{path}"}} {count}'
        )
    lines += [
        "# HELP http_request_errors_total HTTP 5xx responses",
        "# TYPE http_request_errors_total counter",
    ]
    for key, count in sorted(_REQ_ERRORS.items()):
        method, path = key.split(":", 1)
        lines.append(
            f'http_request_errors_total{{method="{method}",path="{path}"}} {count}'
        )
    lines += [
        "# HELP http_request_duration_seconds_sum Cumulative request latency",
        "# TYPE http_request_duration_seconds_sum counter",
    ]
    for key, total in sorted(_REQ_LATENCY_SUM.items()):
        method, path = key.split(":", 1)
        lines.append(
            f'http_request_duration_seconds_sum{{method="{method}",path="{path}"}} {total:.6f}'
        )
    lines += [
        "# HELP auth_login_total Login attempts",
        "# TYPE auth_login_total counter",
        f'auth_login_total{{result="success"}} {_LOGIN_OK}',
        f'auth_login_total{{result="failure"}} {_LOGIN_FAIL}',
    ]
    body = "\n".join(lines) + "\n"
    return Response(content=body, media_type="text/plain; version=0.0.4; charset=utf-8")
