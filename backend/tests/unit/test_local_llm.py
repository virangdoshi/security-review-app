"""Unit tests for local / OpenAI-compatible LLM (Ollama) support."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


def test_validate_local_llm_base_url_allows_loopback():
    from app.services.local_llm import validate_local_llm_base_url

    assert validate_local_llm_base_url("http://127.0.0.1:11434/v1") == "http://127.0.0.1:11434/v1"
    assert validate_local_llm_base_url("http://localhost:11434/v1") == "http://localhost:11434/v1"
    assert (
        validate_local_llm_base_url("http://host.docker.internal:11434/v1")
        == "http://host.docker.internal:11434/v1"
    )


def test_validate_local_llm_base_url_allows_private():
    from app.services.local_llm import validate_local_llm_base_url

    assert validate_local_llm_base_url("http://10.0.0.5:8080/v1") == "http://10.0.0.5:8080/v1"
    assert validate_local_llm_base_url("http://192.168.1.10:1234") == "http://192.168.1.10:1234"


def test_validate_local_llm_base_url_rejects_public():
    from app.services.local_llm import validate_local_llm_base_url

    with pytest.raises(ValueError, match="loopback|private"):
        validate_local_llm_base_url("https://api.openai.com/v1")
    with pytest.raises(ValueError, match="http"):
        validate_local_llm_base_url("ftp://127.0.0.1/v1")


def test_ollama_origin_strips_v1():
    from app.services.local_llm import ollama_origin_from_base_url

    assert ollama_origin_from_base_url("http://127.0.0.1:11434/v1") == "http://127.0.0.1:11434"
    assert ollama_origin_from_base_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434"


@pytest.mark.asyncio
async def test_list_local_models_prefers_ollama_tags():
    from app.services.local_llm import list_local_models

    class FakeResp:
        status = 200

        async def json(self):
            return {"models": [{"name": "llama3.2:latest"}, {"name": "mistral:latest"}]}

        async def text(self):
            return ""

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class FakeSession:
        def get(self, url):
            assert url.endswith("/api/tags")
            return FakeResp()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    with patch("app.services.local_llm.aiohttp.ClientSession", return_value=FakeSession()):
        models, err = await list_local_models("http://127.0.0.1:11434/v1")
    assert err is None
    assert [m["id"] for m in models] == ["llama3.2:latest", "mistral:latest"]


@pytest.mark.asyncio
async def test_extract_components_local_uses_local_client_not_openai():
    from app.services.llm_service import LLMService

    service = LLMService.__new__(LLMService)
    service.default_provider = "local"
    service.openai_client = MagicMock()
    service.openai_responses_client = None
    service.gemini_client = None
    service.local_model = "llama3.2:latest"
    service.local_client = MagicMock()
    service.moderation_service = None

    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(message=MagicMock(content='{"components": []}'), finish_reason="stop")
    ]
    mock_response.usage = MagicMock(total_tokens=1)
    service._chat_completions_create = AsyncMock(return_value=mock_response)
    service._apply_moderation_if_enabled = AsyncMock(side_effect=lambda content, **kw: content)
    service._apply_output_moderation_if_enabled = AsyncMock(
        side_effect=lambda content, **kw: content
    )

    result = await service.extract_components("doc", provider="local")
    components, _raw = result if isinstance(result, tuple) else (result, None)
    assert components == []
    call_kw = service._chat_completions_create.await_args.kwargs
    assert call_kw["model"] == "llama3.2:latest"
    assert call_kw["is_local"] is True
    assert call_kw["client"] is service.local_client


@pytest.mark.asyncio
async def test_local_does_not_fallback_to_openai_security():
    from app.services.llm_service import LLMService

    service = LLMService.__new__(LLMService)
    service.default_provider = "local"
    service.openai_client = MagicMock()
    service.local_client = None
    service.local_model = None
    service.gemini_client = None
    service.anthropic_client = None
    service.openai_responses_client = None

    with pytest.raises(ValueError, match="Local LLM"):
        await service.analyze_security([], "content", provider="local")


def test_embedding_provider_local_uses_openai_if_present():
    from app.services.vector_service import VectorService

    vs = VectorService.__new__(VectorService)
    vs.openai_client = MagicMock()
    vs.llm_service = MagicMock()
    vs.llm_service.default_provider = "local"

    with patch.dict("os.environ", {"GEMINI_API_KEY": "g", "OPENAI_API_KEY": "o"}, clear=False):
        assert vs._resolve_embedding_provider() == "openai"


def test_embedding_provider_local_falls_to_gemini():
    from app.services.vector_service import VectorService

    vs = VectorService.__new__(VectorService)
    vs.openai_client = None
    vs.llm_service = MagicMock()
    vs.llm_service.default_provider = "local"

    with patch.dict("os.environ", {"GEMINI_API_KEY": "g", "OPENAI_API_KEY": ""}, clear=False):
        assert vs._resolve_embedding_provider() == "gemini"


def test_apply_user_llm_settings_sets_local_provider():
    from app.services.local_llm import apply_user_llm_settings
    from app.services.llm_service import LLMService

    db = MagicMock()
    provider_row = MagicMock()
    provider_row.setting_value = "local"

    def query_side_effect(model):
        q = MagicMock()
        def filter(*args, **kwargs):
            # Return provider row for llm_provider, None for local settings
            q.first = MagicMock(return_value=provider_row)
            return q
        q.filter = filter
        return q

    db.query.side_effect = query_side_effect

    service = LLMService.__new__(LLMService)
    service.openai_client = None
    service.anthropic_client = None
    service.gemini_client = None
    service.local_client = MagicMock()
    service.local_model = "llama3.2:latest"
    service.configure_local = MagicMock()
    service.default_provider = "openai"

    # _setting_value will also hit db.query — make first() return None for local keys
    # then provider row for llm_provider. Simpler: patch _setting_value and resolve.
    with patch(
        "app.services.local_llm.resolve_local_llm_config",
        return_value={
            "base_url": "http://127.0.0.1:11434/v1",
            "model": "llama3.2:latest",
            "api_key": "ollama",
            "timeout_seconds": 300,
            "configured": True,
        },
    ):
        with patch("app.services.local_llm._setting_value", return_value=None):
            apply_user_llm_settings(service, db, "user-1")

    assert service.default_provider == "local"
    service.configure_local.assert_called_once()
