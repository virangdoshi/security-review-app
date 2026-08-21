"""Unit tests for Confluence/Notion credential scope persistence helpers."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


class TestUserCredentialScope:
    def test_store_credentials_defaults_selected_databases_for_notion(self, test_db):
        from app.credentials_service import UserIntegrationCredentialsService

        ok = UserIntegrationCredentialsService.store_credentials(
            test_db,
            "user-1",
            "notion",
            "notion",
            {"api_key": "secret_test"},
        )
        assert ok is True
        creds = UserIntegrationCredentialsService.get_credentials(test_db, "user-1", "notion")
        assert creds is not None
        assert creds.get("api_key") == "secret_test"
        assert creds.get("selected_databases") == []

    def test_store_credentials_defaults_selected_spaces_for_confluence(self, test_db):
        from app.credentials_service import UserIntegrationCredentialsService

        ok = UserIntegrationCredentialsService.store_credentials(
            test_db,
            "user-1",
            "confluence",
            "confluence",
            {
                "base_url": "https://example.atlassian.net",
                "username": "u@example.com",
                "api_token": "tok",
            },
        )
        assert ok is True
        creds = UserIntegrationCredentialsService.get_credentials(
            test_db, "user-1", "confluence"
        )
        assert creds is not None
        assert creds.get("selected_spaces") == []

    def test_update_space_preferences_maps_notion_to_selected_databases(self, test_db):
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db, "user-1", "notion", "notion", {"api_key": "secret_test"}
        )
        ok = UserIntegrationCredentialsService.update_space_preferences(
            test_db, "user-1", "notion", ["db-aaa", "db-bbb"]
        )
        assert ok is True
        creds = UserIntegrationCredentialsService.get_credentials(test_db, "user-1", "notion")
        assert creds["selected_databases"] == ["db-aaa", "db-bbb"]

    def test_update_space_preferences_maps_confluence_to_selected_spaces(self, test_db):
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db,
            "user-1",
            "confluence",
            "confluence",
            {
                "base_url": "https://example.atlassian.net",
                "username": "u@example.com",
                "api_token": "tok",
            },
        )
        ok = UserIntegrationCredentialsService.update_space_preferences(
            test_db, "user-1", "confluence", ["ENG", "SEC"]
        )
        assert ok is True
        creds = UserIntegrationCredentialsService.get_credentials(
            test_db, "user-1", "confluence"
        )
        assert creds["selected_spaces"] == ["ENG", "SEC"]

    def test_delete_credentials_deactivates(self, test_db):
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db, "user-1", "notion", "notion", {"api_key": "secret_test"}
        )
        assert UserIntegrationCredentialsService.delete_credentials(
            test_db, "user-1", "notion"
        )
        assert (
            UserIntegrationCredentialsService.get_credentials(test_db, "user-1", "notion")
            is None
        )

    def test_reject_unknown_slug(self, test_db):
        from app.credentials_service import UserIntegrationCredentialsService

        ok = UserIntegrationCredentialsService.store_credentials(
            test_db, "user-1", "sharepoint", "sharepoint", {"site_url": "x"}
        )
        assert ok is False


class TestSeedEnvKnowledgeCredentials:
    def test_seeds_confluence_into_user_table(self, test_db, monkeypatch):
        from app.credentials_service import (
            UserIntegrationCredentialsService,
            seed_env_knowledge_credentials,
        )

        monkeypatch.setenv("SEED_ENV_INTEGRATION_CREDENTIALS", "true")
        monkeypatch.setenv("CONFLUENCE_URL", "https://acme.atlassian.net/wiki")
        monkeypatch.setenv("CONFLUENCE_USERNAME", "u@acme.com")
        monkeypatch.setenv("CONFLUENCE_API_TOKEN", "tok-123")
        monkeypatch.delenv("NOTION_API_KEY", raising=False)

        stats = seed_env_knowledge_credentials(test_db, "admin-1")
        assert "user:confluence" in stats["seeded"]
        creds = UserIntegrationCredentialsService.get_credentials(
            test_db, "admin-1", "confluence"
        )
        assert creds is not None
        assert creds["base_url"] == "https://acme.atlassian.net/wiki"
        assert creds["username"] == "u@acme.com"
        assert creds["api_token"] == "tok-123"

        # Idempotent — does not overwrite
        monkeypatch.setenv("CONFLUENCE_API_TOKEN", "tok-CHANGED")
        stats2 = seed_env_knowledge_credentials(test_db, "admin-1")
        assert "confluence_user_exists" in stats2["skipped"]
        creds2 = UserIntegrationCredentialsService.get_credentials(
            test_db, "admin-1", "confluence"
        )
        assert creds2["api_token"] == "tok-123"

    def test_seeds_legacy_when_no_user(self, test_db, monkeypatch):
        from app.credentials_service import (
            IntegrationCredentialsService,
            seed_env_knowledge_credentials,
        )

        monkeypatch.setenv("SEED_ENV_INTEGRATION_CREDENTIALS", "true")
        monkeypatch.setenv("CONFLUENCE_URL", "https://acme.atlassian.net")
        monkeypatch.setenv("CONFLUENCE_USERNAME", "u")
        monkeypatch.setenv("CONFLUENCE_API_TOKEN", "t")
        monkeypatch.delenv("NOTION_API_KEY", raising=False)

        stats = seed_env_knowledge_credentials(test_db, None)
        assert "legacy:confluence" in stats["seeded"]
        creds = IntegrationCredentialsService.get_credentials(test_db, "confluence-main")
        assert creds is not None
        assert creds["api_token"] == "t"

    def test_disabled_by_flag(self, test_db, monkeypatch):
        from app.credentials_service import seed_env_knowledge_credentials

        monkeypatch.setenv("SEED_ENV_INTEGRATION_CREDENTIALS", "false")
        monkeypatch.setenv("CONFLUENCE_URL", "https://acme.atlassian.net")
        monkeypatch.setenv("CONFLUENCE_USERNAME", "u")
        monkeypatch.setenv("CONFLUENCE_API_TOKEN", "t")

        stats = seed_env_knowledge_credentials(test_db, "admin-1")
        assert stats["seeded"] == []
        assert "env_seed_disabled" in stats["skipped"]
