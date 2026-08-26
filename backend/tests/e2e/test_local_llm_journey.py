"""
API E2E: local / Ollama LLM settings journey.

Covers Settings UI backend paths: get config → list models → save →
select as default provider → status reflects local. External Ollama is mocked.
Does not require a running frontend or real Ollama process.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.database import UserSettingsTable
from app.services.local_llm import SETTING_BASE_URL, SETTING_MODEL

pytestmark = pytest.mark.e2e

LOCAL_BASE = "http://127.0.0.1:11434/v1"
LOCAL_MODEL = "llama3.2:latest"


def _login(client, email: str, password: str = "CorrectHorseBattery9!") -> None:
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text


def _mock_ollama_models(models=None, error=None):
    if models is None:
        models = [
            {"id": LOCAL_MODEL, "name": LOCAL_MODEL},
            {"id": "mistral:latest", "name": "mistral:latest"},
        ]
    return patch(
        "app.routers.settings.list_local_models",
        new_callable=AsyncMock,
        return_value=(models, error),
    )


class TestE2ELocalLlmSettingsJourney:
    def test_configure_local_llm_list_models_set_provider(
        self, test_client, admin_user, test_db
    ):
        _login(test_client, admin_user.email)
        uid = str(admin_user.id)

        # 1) Initial config (env defaults; not configured until model saved)
        cfg = test_client.get("/api/settings/local-llm")
        assert cfg.status_code == 200, cfg.text
        body = cfg.json()
        assert "base_url" in body
        assert "configured" in body

        # 2) Refresh models (Settings UI dropdown)
        with _mock_ollama_models():
            listed = test_client.get(
                f"/api/settings/local-llm/models?base_url={LOCAL_BASE}"
            )
        assert listed.status_code == 200, listed.text
        models = listed.json()["models"]
        assert any(m["id"] == LOCAL_MODEL for m in models)
        assert listed.json().get("error") in (None, "")

        # 3) Reject public SSRF base URL
        with _mock_ollama_models():
            bad = test_client.put(
                "/api/settings/local-llm",
                json={
                    "base_url": "https://api.openai.com/v1",
                    "model": LOCAL_MODEL,
                },
            )
        assert bad.status_code == 400

        # 4) Reject model not on live list
        with _mock_ollama_models():
            unknown = test_client.put(
                "/api/settings/local-llm",
                json={"base_url": LOCAL_BASE, "model": "not-installed:latest"},
            )
        assert unknown.status_code == 400
        assert "not available" in unknown.json()["detail"].lower()

        # 5) Save valid local config
        with _mock_ollama_models():
            saved = test_client.put(
                "/api/settings/local-llm",
                json={
                    "base_url": LOCAL_BASE,
                    "model": LOCAL_MODEL,
                    "api_key": "ollama",
                },
            )
        assert saved.status_code == 200, saved.text
        assert saved.json()["configured"] is True
        assert saved.json()["model"] == LOCAL_MODEL
        assert saved.json()["base_url"] == LOCAL_BASE

        # Persisted under the authenticated user (not legacy "default")
        row_url = (
            test_db.query(UserSettingsTable)
            .filter(
                UserSettingsTable.user_id == uid,
                UserSettingsTable.setting_key == SETTING_BASE_URL,
            )
            .first()
        )
        row_model = (
            test_db.query(UserSettingsTable)
            .filter(
                UserSettingsTable.user_id == uid,
                UserSettingsTable.setting_key == SETTING_MODEL,
            )
            .first()
        )
        assert row_url is not None and row_url.setting_value == LOCAL_BASE
        assert row_model is not None and row_model.setting_value == LOCAL_MODEL
        assert (
            test_db.query(UserSettingsTable)
            .filter(
                UserSettingsTable.user_id == "default",
                UserSettingsTable.setting_key == SETTING_MODEL,
            )
            .first()
            is None
        )

        # 6) Provider status includes available local
        with patch("app.routers.settings.LLMService") as MockLLM:
            inst = MagicMock()
            inst.openai_client = None
            inst.anthropic_client = None
            inst.gemini_client = None
            inst.local_client = MagicMock()
            MockLLM.return_value = inst
            status = test_client.get("/api/settings/providers")
        assert status.status_code == 200, status.text
        providers = {p["provider"]: p for p in status.json()["providers"]}
        assert "local" in providers
        assert providers["local"]["available"] is True
        assert providers["local"]["model"] == LOCAL_MODEL

        # 7) Select local as default provider
        with patch("app.routers.settings.LLMService") as MockLLM:
            inst = MagicMock()
            inst.openai_client = None
            inst.anthropic_client = None
            inst.gemini_client = None
            inst.local_client = MagicMock()
            MockLLM.return_value = inst
            set_p = test_client.post(
                "/api/settings/provider", json={"provider": "local"}
            )
        assert set_p.status_code == 200, set_p.text
        assert set_p.json()["provider"] == "local"

        provider_row = (
            test_db.query(UserSettingsTable)
            .filter(
                UserSettingsTable.user_id == uid,
                UserSettingsTable.setting_key == "llm_provider",
            )
            .first()
        )
        assert provider_row is not None
        assert provider_row.setting_value == "local"

        # 8) Connectivity test endpoint
        with _mock_ollama_models():
            probe = test_client.post("/api/settings/local-llm/test")
        assert probe.status_code == 200, probe.text
        assert probe.json()["ok"] is True
        assert probe.json()["model_count"] >= 1

    def test_cannot_select_local_before_configured(
        self, test_client, admin_user, test_db
    ):
        _login(test_client, admin_user.email)

        with patch("app.routers.settings.LLMService") as MockLLM:
            inst = MagicMock()
            inst.openai_client = None
            inst.anthropic_client = None
            inst.gemini_client = None
            inst.local_client = None
            MockLLM.return_value = inst
            # Ensure no user local model saved
            test_db.query(UserSettingsTable).filter(
                UserSettingsTable.user_id == str(admin_user.id),
                UserSettingsTable.setting_key.in_([SETTING_MODEL, SETTING_BASE_URL]),
            ).delete(synchronize_session=False)
            test_db.commit()

            with patch(
                "app.routers.settings.load_local_llm_config_for_user",
                return_value={
                    "base_url": LOCAL_BASE,
                    "model": "",
                    "api_key": "ollama",
                    "timeout_seconds": 300,
                    "configured": False,
                },
            ):
                resp = test_client.post(
                    "/api/settings/provider", json={"provider": "local"}
                )
        assert resp.status_code == 400
        assert "not available" in resp.json()["detail"].lower()

    def test_chat_applies_local_provider_for_authenticated_user(
        self, test_client, admin_user, test_db
    ):
        """Regression: llm_provider is read for current user, not user_id=default."""
        _login(test_client, admin_user.email)
        uid = str(admin_user.id)

        with _mock_ollama_models():
            assert (
                test_client.put(
                    "/api/settings/local-llm",
                    json={"base_url": LOCAL_BASE, "model": LOCAL_MODEL},
                ).status_code
                == 200
            )

        with patch("app.routers.settings.LLMService") as MockLLM:
            inst = MagicMock()
            inst.openai_client = None
            inst.anthropic_client = None
            inst.gemini_client = None
            inst.local_client = MagicMock()
            MockLLM.return_value = inst
            assert (
                test_client.post(
                    "/api/settings/provider", json={"provider": "local"}
                ).status_code
                == 200
            )

        captured = {}

        def fake_apply(llm_service, db, user_id):
            captured["user_id"] = user_id
            llm_service.default_provider = "local"
            llm_service.local_client = MagicMock()
            llm_service.local_model = LOCAL_MODEL

        mock_llm = MagicMock()
        mock_llm.generate_chat_response = AsyncMock(return_value="hello from local")
        mock_llm.openai_client = None
        mock_llm.anthropic_client = None
        mock_llm.gemini_client = None
        mock_llm.local_client = MagicMock()
        mock_llm.local_model = LOCAL_MODEL
        mock_llm.default_provider = "openai"

        with patch("app.routers.chat.LLMService", return_value=mock_llm), patch(
            "app.services.local_llm.apply_user_llm_settings", side_effect=fake_apply
        ):
            chat = test_client.post(
                "/api/chat",
                json={"message": "ping", "analysis_context": None, "chat_history": []},
            )
        assert chat.status_code == 200, chat.text
        assert captured.get("user_id") == uid
        assert mock_llm.default_provider == "local"
        mock_llm.generate_chat_response.assert_awaited()
