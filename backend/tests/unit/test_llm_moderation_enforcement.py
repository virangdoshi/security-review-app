"""Unit tests for LLM moderation enforce/fail-closed behavior."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.services.moderation_service import ModerationAction, ModerationResult


@pytest.mark.unit
@pytest.mark.asyncio
async def test_output_block_does_not_leak_content(monkeypatch):
    from app.services.llm_service import LLMService

    service = object.__new__(LLMService)
    service.moderation_service = SimpleNamespace(
        moderate_output=AsyncMock(
            return_value=ModerationResult(
                flagged=True,
                categories={},
                action=ModerationAction.BLOCK,
                reason="policy",
                confidence=1.0,
                sanitized_content=None,
            )
        )
    )
    out = await service._apply_output_moderation_if_enabled(
        "SECRET_PAYLOAD_SHOULD_NOT_APPEAR", "test", user_id="u1"
    )
    assert "SECRET_PAYLOAD_SHOULD_NOT_APPEAR" not in out
    assert "blocked" in out.lower()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_input_moderation_fails_closed_in_production(monkeypatch):
    from app.services.llm_service import LLMService

    monkeypatch.setenv("ENVIRONMENT", "production")
    from app.config import get_settings

    get_settings.cache_clear()

    service = object.__new__(LLMService)
    service.moderation_service = SimpleNamespace(
        moderate_input=AsyncMock(side_effect=RuntimeError("api down"))
    )
    with pytest.raises(ValueError, match="moderation unavailable"):
        await service._apply_moderation_if_enabled("hello", "test", user_id="u1")

    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_missing_moderation_service_fails_closed_in_production(monkeypatch):
    from app.services.llm_service import LLMService

    monkeypatch.setenv("ENVIRONMENT", "production")
    from app.config import get_settings

    get_settings.cache_clear()

    service = object.__new__(LLMService)
    service.moderation_service = None
    with pytest.raises(ValueError, match="moderation unavailable"):
        await service._apply_moderation_if_enabled("hello", "test", user_id="u1")

    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_openai_moderate_fails_closed_without_client(monkeypatch):
    from app.config import get_settings
    from app.services.moderation_service import ModerationService

    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()

    service = ModerationService(openai_client=None)
    with pytest.raises(RuntimeError, match="not configured"):
        await service._openai_moderate("hello")

    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()
