"""In-process background task runner (Celery-ready interface).

Production can later swap ``enqueue`` to Celery/RQ without changing callers.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Coroutine, Set

logger = logging.getLogger(__name__)

AsyncFn = Callable[..., Awaitable[Any]]

# Strong refs so fire-and-forget tasks are not GC'd mid-run (asyncio only
# keeps weak refs to Task objects).
_BACKGROUND_TASKS: Set[asyncio.Task] = set()


def _on_task_done(task: asyncio.Task, name: str) -> None:
    _BACKGROUND_TASKS.discard(task)
    if task.cancelled():
        logger.warning("background task %s cancelled", name)
        return
    exc = task.exception()
    if exc is not None:
        logger.error("background task %s failed: %s", name, exc)


def enqueue(coro_factory: Callable[[], Coroutine[Any, Any, Any]], *, name: str = "task") -> None:
    """Schedule a coroutine on the running event loop (fire-and-forget).

    Raises RuntimeError if called without a running loop — callers must not
    block request workers with ``asyncio.run``.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError as exc:
        raise RuntimeError(
            f"Cannot enqueue background task {name!r}: no running event loop"
        ) from exc

    task = loop.create_task(coro_factory(), name=name)
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(lambda t: _on_task_done(t, name))
    logger.debug("enqueued background task %s", name)
