"""Unit tests: no cross-provider LLM/embedding fallbacks; OpenAI→OpenAI OK."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


def test_openai_default_not_switched_to_gemini_when_openai_missing():
    from app.services.llm_service import LLMService

    with patch.dict(
        "os.environ",
        {
            "DEFAULT_LLM_PROVIDER": "openai",
            "OPENAI_API_KEY": "",
            "GEMINI_API_KEY": "gemini-only-key",
            "ANTHROPIC_API_KEY": "",
        },
        clear=False,
    ):
        with patch("app.services.llm_service.genai", MagicMock()):
            service = LLMService()
    assert service.default_provider == "openai"


@pytest.mark.asyncio
async def test_anthropic_security_does_not_call_openai():
    from app.services.llm_service import LLMService

    service = LLMService.__new__(LLMService)
    service.default_provider = "anthropic"
    service.anthropic_client = MagicMock()
    service.openai_client = MagicMock()
    service._analyze_security_with_openai = AsyncMock(
        return_value={"findings": []}
    )

    with pytest.raises(NotImplementedError, match="no cross-provider fallback"):
        await service._analyze_security_with_anthropic([], "content")
    service._analyze_security_with_openai.assert_not_called()


@pytest.mark.asyncio
async def test_extract_components_anthropic_does_not_use_openai():
    from app.services.llm_service import LLMService

    service = LLMService.__new__(LLMService)
    service.default_provider = "anthropic"
    service.openai_client = MagicMock()
    service.openai_responses_client = None
    service.gemini_client = None

    with pytest.raises(ValueError, match="Anthropic"):
        await service.extract_components("hello", provider="anthropic")


def test_embedding_provider_follows_llm_default_only():
    from app.services.vector_service import VectorService

    vs = VectorService.__new__(VectorService)
    vs.openai_client = MagicMock()
    vs.llm_service = MagicMock()
    vs.llm_service.default_provider = "openai"

    with patch.dict("os.environ", {"GEMINI_API_KEY": "present"}, clear=False):
        assert vs._resolve_embedding_provider() == "openai"

    vs.llm_service.default_provider = "gemini"
    with patch.dict("os.environ", {"GEMINI_API_KEY": "present"}, clear=False):
        assert vs._resolve_embedding_provider() == "gemini"


@pytest.mark.asyncio
async def test_gemini_embeddings_do_not_fallback_to_openai():
    from app.services.vector_service import VectorService

    vs = VectorService.__new__(VectorService)
    vs.openai_client = MagicMock()
    vs._create_openai_embeddings = AsyncMock(return_value=[[0.1, 0.2]])

    with patch.dict("os.environ", {"GEMINI_API_KEY": ""}, clear=False):
        result = await vs._create_gemini_embeddings(["hello"])

    assert result == []
    vs._create_openai_embeddings.assert_not_called()
