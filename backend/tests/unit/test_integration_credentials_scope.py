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
