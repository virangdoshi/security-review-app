"""
End-to-end API journeys for auth, admin users, and knowledge integrations.

These tests exercise the full FastAPI stack with an in-memory DB and mocked
external providers (Notion/Confluence). They do not require a running frontend.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.e2e


class TestE2EAuthAdminIntegrationsJourney:
    """Full journey: admin login → create user → user login → connect Notion → scope → disconnect."""

    def test_admin_provisions_user_then_user_connects_notion(
        self, test_client, admin_user, test_db
    ):
        # 1) Admin cookie login
        login = test_client.post(
            "/api/auth/login",
            json={"email": admin_user.email, "password": "CorrectHorseBattery9!"},
        )
        assert login.status_code == 200
        assert login.json()["token_type"] == "cookie"
        assert "access_token" in login.cookies

        me = test_client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["is_superuser"] is True

        # 2) Admin creates a teammate
        teammate_email = "teammate@example.com"
        create = test_client.post(
            "/api/users",
            json={
                "email": teammate_email,
                "password": "CorrectHorseBattery9!",
                "name": "Teammate",
                "is_superuser": False,
            },
        )
        assert create.status_code == 201, create.text

        users = test_client.get("/api/users")
        assert users.status_code == 200
        assert any(u["email"] == teammate_email for u in users.json())

        # 3) Logout admin, login as teammate
        test_client.post("/api/auth/logout")
        test_client.cookies.clear()

        user_login = test_client.post(
            "/api/auth/login",
            json={"email": teammate_email, "password": "CorrectHorseBattery9!"},
        )
        assert user_login.status_code == 200

        # Non-admin cannot list users
        forbidden = test_client.get("/api/users")
        assert forbidden.status_code == 403

        # 4) Connect Notion (mocked live validation)
        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=True)
        mock_notion.close = AsyncMock()
        mock_notion.list_spaces = AsyncMock(
            return_value=[
                {
                    "id": "db-1",
                    "key": "db-1",
                    "name": "Security",
                    "type": "notion",
                }
            ]
        )

        with patch(
            "app.routers.knowledge_integrations.NotionIntegration",
            return_value=mock_notion,
        ):
            connect = test_client.post(
                "/api/integrations/notion/connect",
                json={
                    "integration_type": "notion",
                    "credentials": {"api_key": "secret_live"},
                },
            )
            assert connect.status_code == 200, connect.text
            assert connect.json()["connection_status"] == "connected"

            spaces = test_client.get("/api/integrations/notion/spaces")
            assert spaces.status_code == 200
            assert spaces.json()["total"] == 1

        # 5) Persist database scope (parity with Confluence spaces)
        put = test_client.put(
            "/api/integrations/notion/spaces",
            json=["db-1"],
        )
        assert put.status_code == 200, put.text

        # 6) SharePoint still rejected
        bad = test_client.post(
            "/api/integrations/sharepoint/connect",
            json={
                "integration_type": "sharepoint",
                "credentials": {"site_url": "https://x.sharepoint.com"},
            },
        )
        assert bad.status_code == 400

        # 7) Protected analysis route works when authenticated
        analyses = test_client.get("/api/analysis/analyses")
        assert analyses.status_code == 200

        # 8) Disconnect Notion
        disc = test_client.delete("/api/integrations/notion")
        assert disc.status_code == 200

        listed = test_client.get("/api/integrations")
        names = [i["integration_name"] for i in listed.json().get("integrations", [])]
        assert "notion" not in names

        # 9) Logout
        out = test_client.post("/api/auth/logout")
        assert out.status_code == 200
        test_client.cookies.clear()
        assert test_client.get("/api/auth/me").status_code == 401


class TestE2EConfluenceParityJourney:
    def test_confluence_connect_spaces_disconnect(self, test_client, registered_user):
        login = test_client.post(
            "/api/auth/login",
            json={
                "email": registered_user.email,
                "password": "CorrectHorseBattery9!",
            },
        )
        assert login.status_code == 200

        mock_conf = MagicMock()
        mock_conf.authenticate = AsyncMock(return_value=True)
        mock_conf.close = AsyncMock()
        mock_conf.list_spaces = AsyncMock(
            return_value=[{"key": "SEC", "name": "Security", "id": "SEC"}]
        )

        with patch(
            "app.routers.knowledge_integrations.ConfluenceIntegration",
            return_value=mock_conf,
        ):
            connect = test_client.post(
                "/api/integrations/confluence/connect",
                json={
                    "integration_type": "confluence",
                    "credentials": {
                        "base_url": "https://example.atlassian.net",
                        "username": "u@example.com",
                        "api_token": "tok",
                    },
                },
            )
            assert connect.status_code == 200
            spaces = test_client.get("/api/integrations/confluence/spaces")
            assert spaces.status_code == 200

        put = test_client.put(
            "/api/integrations/confluence/spaces", json=["SEC"]
        )
        assert put.status_code == 200

        assert test_client.delete("/api/integrations/confluence").status_code == 200
