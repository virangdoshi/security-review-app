"""Regression: OpenAI extract_components must not crash on raw-output capture."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm_service import LLMService


@pytest.mark.asyncio
async def test_openai_extract_components_does_not_raise_undefined_transaction_id():
    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(
            message=MagicMock(
                content=json.dumps(
                    {
                        "components": [
                            {
                                "id": "api",
                                "name": "API Gateway",
                                "type": "api",
                                "description": "Public API",
                                "trust_boundary": "external",
                                "data_classification": "internal",
                                "security_controls": ["mTLS"],
                                "technologies": ["Kong"],
                            }
                        ]
                    }
                )
            ),
            finish_reason="stop",
        )
    ]
    # Match OpenAI chat CompletionUsage (no input_tokens/output_tokens)
    mock_response.usage = SimpleNamespace(
        prompt_tokens=10, completion_tokens=20, total_tokens=30
    )

    openai_client = MagicMock()
    openai_client.chat.completions.create = AsyncMock(return_value=mock_response)

    with patch.dict(
        "os.environ",
        {"OPENAI_API_KEY": "test-key", "DEFAULT_LLM_PROVIDER": "openai"},
    ):
        service = LLMService()
        service.openai_client = openai_client
        service.gemini_client = None
        service.anthropic_client = None
        service.default_provider = "openai"
        service._apply_moderation_if_enabled = AsyncMock(
            side_effect=lambda **kw: kw["content"]
        )
        service._apply_output_moderation_if_enabled = AsyncMock(
            side_effect=lambda **kw: kw["content"]
        )

        result = await service.extract_components("A system with an API gateway.")

    components = result[0] if isinstance(result, tuple) else result
    assert len(components) == 1
    assert components[0].name == "API Gateway"
