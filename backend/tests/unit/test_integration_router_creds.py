"""Unit tests for Jira/Confluence credential tenancy on export routers."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest


@pytest.mark.unit
def test_jira_creds_prefer_user_scoped():
    from app.routers.jira import _get_jira_credentials

    db = MagicMock()
    user = SimpleNamespace(id="u1", is_superuser=False)
    with patch(
        "app.routers.jira.UserIntegrationCredentialsService.get_credentials",
        return_value={"base_url": "https://jira.example"},
    ) as user_get, patch(
        "app.routers.jira.IntegrationCredentialsService.get_credentials"
    ) as legacy_get:
        creds = _get_jira_credentials(db, user)
    assert creds["base_url"] == "https://jira.example"
    user_get.assert_called_once_with(db, "u1", "jira")
    legacy_get.assert_not_called()


@pytest.mark.unit
def test_jira_legacy_denied_for_non_superuser():
    from app.routers.jira import _get_jira_credentials

    db = MagicMock()
    user = SimpleNamespace(id="u1", is_superuser=False)
    with patch(
        "app.routers.jira.UserIntegrationCredentialsService.get_credentials",
        return_value=None,
    ), patch(
        "app.routers.jira.IntegrationCredentialsService.get_credentials",
        return_value={"base_url": "https://shared"},
    ) as legacy_get:
        assert _get_jira_credentials(db, user) is None
    legacy_get.assert_not_called()


@pytest.mark.unit
def test_jira_legacy_allowed_for_superuser():
    from app.routers.jira import _get_jira_credentials

    db = MagicMock()
    user = SimpleNamespace(id="admin", is_superuser=True)
    with patch(
        "app.routers.jira.UserIntegrationCredentialsService.get_credentials",
        return_value=None,
    ), patch(
        "app.routers.jira.IntegrationCredentialsService.get_credentials",
        return_value={"base_url": "https://shared"},
    ) as legacy_get:
        creds = _get_jira_credentials(db, user)
    assert creds["base_url"] == "https://shared"
    legacy_get.assert_called_once_with(db, "jira-main")
