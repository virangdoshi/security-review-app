"""Unit tests for multi-worker startup leadership flock."""

from __future__ import annotations

import pytest


@pytest.mark.unit
def test_try_acquire_leader_exclusive(tmp_path, monkeypatch):
    from app.config import get_settings
    from app import worker_leadership as wl

    get_settings.cache_clear()
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    wl._lock_handles.clear()

    assert wl.try_acquire_leader("unit_leader.lock") is True
    # Same process already holds it.
    assert wl.try_acquire_leader("unit_leader.lock") is True

    # Simulate a peer process by clearing the in-memory handle while flock remains.
    held = wl._lock_handles.pop("unit_leader.lock")
    assert wl.try_acquire_leader("unit_leader.lock") is False
    held.close()
    wl._lock_handles.clear()
    get_settings.cache_clear()


@pytest.mark.unit
def test_try_acquire_leader_fails_closed_in_production(tmp_path, monkeypatch):
    from app.config import get_settings
    from app import worker_leadership as wl

    get_settings.cache_clear()
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    wl._lock_handles.clear()

    # Force flock itself to fail with a non-contention error after open succeeds.
    def boom_flock(*_args, **_kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr(wl.fcntl, "flock", boom_flock)

    assert wl.try_acquire_leader("prod_leader.lock") is False
    wl._lock_handles.clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()
