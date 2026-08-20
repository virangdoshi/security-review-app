"""In-process background task runner (Celery-ready interface).

Production can later swap ``enqueue`` to Celery/RQ without changing callers.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Coroutine, Optional

logger = logging.getLogger(__name__)

AsyncFn = Callable[..., Awaitable[Any]]


def enqueue(coro_factory: Callable[[], Coroutine[Any, Any, Any]], *, name: str = "task") -> None:
    """Schedule a coroutine on the running event loop (fire-and-forget)."""
    try:
        loop = asyncio.get_running_loop()
        task = loop.create_task(coro_factory())
        task.add_done_callback(
            lambda t: logger.error("background task %s failed: %s", name, t.exception())
            if t.exception()
            else None
        )
        logger.debug("enqueued background task %s", name)
    except RuntimeError:
        # No running loop (sync context) — run to completion
        asyncio.run(coro_factory())
