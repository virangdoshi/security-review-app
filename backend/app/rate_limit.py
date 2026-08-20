"""Shared rate limiting configuration."""

import os

from slowapi import Limiter
from slowapi.util import get_remote_address

# Disable in pytest / explicit opt-out so suites that hit login many times
# do not trip 429s (10/minute on /login).
_enabled = os.getenv("DISABLE_RATE_LIMIT", "").lower() not in ("1", "true", "yes")
if os.getenv("PYTEST_CURRENT_TEST") or os.getenv("TESTING", "").lower() in (
    "1",
    "true",
    "yes",
):
    _enabled = False

limiter = Limiter(key_func=get_remote_address, enabled=_enabled)
