"""Process-level leadership helpers for multi-worker Gunicorn startups."""

from __future__ import annotations

import fcntl
import logging
from pathlib import Path
from typing import IO, Optional

logger = logging.getLogger(__name__)

_lock_handles: dict[str, IO[str]] = {}


def try_acquire_leader(lock_name: str = "startup_leader.lock") -> bool:
    """
    Non-blocking exclusive flock under UPLOAD_DIR/.locks.

    Returns True for the first process that acquires the lock; False for peers.
    The lock is held for the process lifetime (handle kept open).
    """
    if lock_name in _lock_handles:
        return True

    from app.config import get_settings

    lock_dir = Path(get_settings().upload_dir) / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    path = lock_dir / lock_name
    handle: Optional[IO[str]] = None
    try:
        handle = open(path, "a+", encoding="utf-8")
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        handle.seek(0)
        handle.truncate()
        handle.write(f"pid={__import__('os').getpid()}\n")
        handle.flush()
        _lock_handles[lock_name] = handle
        logger.info("Acquired worker leadership lock %s", path)
        return True
    except BlockingIOError:
        if handle is not None:
            handle.close()
        logger.info("Another worker holds leadership lock %s — skipping leader tasks", path)
        return False
    except Exception:
        if handle is not None:
            handle.close()
        from app.config import is_production_like

        if is_production_like():
            # Multi-worker prod must not duplicate indexing when the lock volume is broken.
            logger.exception(
                "Failed to acquire leadership lock %s; failing closed (skip leader tasks)",
                path,
            )
            return False
        logger.exception(
            "Failed to acquire leadership lock %s; failing open for local/dev",
            path,
        )
        return True
