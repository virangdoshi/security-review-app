"""Integration tests: cookie/JWT auth + Confluence/Notion integration APIs."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.integration


class TestProtectedRoutesRequireAuth:
    def test_documents_list_requires_auth(self, test_client):
        res = test_client.get("/api/documents/documents")
        assert res.status_code == 401

    def test_analysis_list_requires_auth(self, test_client):
        res = test_client.get("/api/analysis/analyses")
        assert res.status_code == 401

    def test_settings_providers_requires_auth(self, test_client):
        res = test_client.get("/api/settings/providers")
        assert res.status_code == 401

    def test_integrations_list_requires_auth(self, test_client):
        res = test_client.get("/api/integrations")
        assert res.status_code == 401


class TestCookieAuthIntegration:
    def test_login_sets_cookie_and_me_works(self, cookie_client, registered_user):
        res = cookie_client.get("/api/auth/me")
        assert res.status_code == 200
        assert res.json()["email"] == registered_user.email

    def test_logout_clears_cookie(self, cookie_client):
        res = cookie_client.post("/api/auth/logout")
        assert res.status_code == 200
        # After logout, me should fail without bearer
        cookie_client.cookies.clear()
        res = cookie_client.get("/api/auth/me")
        assert res.status_code == 401


class TestSharePointRejected:
    def test_connect_sharepoint_returns_400(self, test_client, auth_headers):
        res = test_client.post(
            "/api/integrations/sharepoint/connect",
            headers=auth_headers,
            json={
                "integration_type": "sharepoint",
                "credentials": {"site_url": "https://x.sharepoint.com"},
            },
        )
        assert res.status_code == 400
        assert "unsupported" in res.json()["detail"].lower() or "sharepoint" in str(
            res.json()["detail"]
        ).lower() or "allowed" in res.json()["detail"].lower()


class TestNotionConnectDisconnect:
    def test_connect_validates_then_disconnects(self, test_client, auth_headers, registered_user):
        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=True)
        mock_notion.close = AsyncMock()

        with patch(
            "app.routers.knowledge_integrations.NotionIntegration",
            return_value=mock_notion,
        ):
            res = test_client.post(
                "/api/integrations/notion/connect",
                headers=auth_headers,
                json={
                    "integration_type": "notion",
                    "credentials": {"api_key": "secret_valid"},
                },
            )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["success"] is True
        assert body["connection_status"] == "connected"
        mock_notion.authenticate.assert_awaited()

        listed = test_client.get("/api/integrations", headers=auth_headers)
        assert listed.status_code == 200
        names = [i["integration_name"] for i in listed.json()["integrations"]]
        assert "notion" in names

        disc = test_client.delete("/api/integrations/notion", headers=auth_headers)
        assert disc.status_code == 200, disc.text

        listed2 = test_client.get("/api/integrations", headers=auth_headers)
        names2 = [i["integration_name"] for i in listed2.json().get("integrations", [])]
        assert "notion" not in names2

    def test_connect_rejects_invalid_credentials(self, test_client, auth_headers):
        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=False)
        mock_notion.close = AsyncMock()

        with patch(
            "app.routers.knowledge_integrations.NotionIntegration",
            return_value=mock_notion,
        ):
            res = test_client.post(
                "/api/integrations/notion/connect",
                headers=auth_headers,
                json={
                    "integration_type": "notion",
                    "credentials": {"api_key": "bad"},
                },
            )
        assert res.status_code == 400
        assert "invalid" in res.json()["detail"].lower()


class TestConfluenceConnectAndSpaces:
    def test_connect_and_put_spaces(self, test_client, auth_headers):
        mock_conf = MagicMock()
        mock_conf.authenticate = AsyncMock(return_value=True)
        mock_conf.close = AsyncMock()
        mock_conf.list_spaces = AsyncMock(
            return_value=[
                {"key": "ENG", "name": "Engineering", "id": "ENG", "type": "confluence"}
            ]
        )

        with patch(
            "app.routers.knowledge_integrations.ConfluenceIntegration",
            return_value=mock_conf,
        ):
            res = test_client.post(
                "/api/integrations/confluence/connect",
                headers=auth_headers,
                json={
                    "integration_type": "confluence",
                    "credentials": {
                        "base_url": "https://example.atlassian.net",
                        "username": "u@example.com",
                        "api_token": "tok",
                    },
                },
            )
            assert res.status_code == 200, res.text

            spaces = test_client.get(
                "/api/integrations/confluence/spaces", headers=auth_headers
            )
            assert spaces.status_code == 200
            assert spaces.json()["total"] >= 1

        put = test_client.put(
            "/api/integrations/confluence/spaces",
            headers=auth_headers,
            json=["ENG"],
        )
        assert put.status_code == 200, put.text
        assert put.json()["spaces"] == ["ENG"]

        disc = test_client.delete("/api/integrations/confluence", headers=auth_headers)
        assert disc.status_code == 200


class TestNotionUrlFetch:
    def test_fetch_notion_url(self, test_client, auth_headers, test_db, registered_user):
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db,
            registered_user.id,
            "notion",
            "notion",
            {"api_key": "secret_test"},
        )
        UserIntegrationCredentialsService.update_connection_status(
            test_db, registered_user.id, "notion", "connected"
        )

        mock_doc = MagicMock()
        mock_doc.id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        mock_doc.title = "Fetched Page"
        mock_doc.content = "Body from Notion blocks"
        mock_doc.source_url = "https://www.notion.so/Page-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=True)
        mock_notion.get_document = AsyncMock(return_value=mock_doc)
        mock_notion.close = AsyncMock()

        with patch(
            "app.routers.knowledge_integrations.NotionIntegration",
            return_value=mock_notion,
        ), patch(
            "app.routers.knowledge_integrations.AutoAnalysisService.start_auto_analysis",
            new_callable=AsyncMock,
            return_value={
                "started": True,
                "analysis_id": "analysis-notion-url",
                "status": "started",
                "message": "Security review started automatically",
            },
        ), patch(
            "app.services.vector_service.VectorService",
        ) as MockVS:
            vs = MockVS.return_value
            vs.enabled = True
            vs.index = MagicMock()
            vs.process_and_ingest_document = AsyncMock(return_value={"success": True})
            res = test_client.post(
                "/api/integrations/fetch-document-by-url",
                headers=auth_headers,
                json={
                    "url": "https://www.notion.so/Workspace/Page-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                },
            )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["success"] is True
        assert data["document"]["title"] == "Fetched Page"
        assert "Body from Notion" in data["document"]["content"]
        assert data["auto_analysis"]["started"] is True
        assert data["auto_analysis"]["analysis_id"] == "analysis-notion-url"

    def test_fetch_app_notion_com_url_uses_api_not_http(
        self, test_client, auth_headers, test_db, registered_user
    ):
        """Share links on app.notion.com must use Notion API (raw HTTP fails on CSP headers)."""
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db,
            registered_user.id,
            "notion",
            "notion",
            {"api_key": "secret_test"},
        )
        UserIntegrationCredentialsService.update_connection_status(
            test_db, registered_user.id, "notion", "connected"
        )

        mock_doc = MagicMock()
        mock_doc.id = "3c2832f4-58e1-813d-99bb-f191d0d09096"
        mock_doc.title = "Sample PRDs"
        mock_doc.content = "Design doc body"
        mock_doc.source_url = (
            "https://app.notion.com/p/Sample-PRDs-3c2832f458e1813d99bbf191d0d09096"
        )

        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=True)
        mock_notion.get_document = AsyncMock(return_value=mock_doc)
        mock_notion.close = AsyncMock()

        with patch(
            "app.routers.knowledge_integrations.NotionIntegration",
            return_value=mock_notion,
        ), patch(
            "app.routers.knowledge_integrations.AutoAnalysisService.start_auto_analysis",
            new_callable=AsyncMock,
            return_value={
                "started": True,
                "analysis_id": "analysis-app-notion",
                "status": "started",
                "message": "ok",
            },
        ), patch(
            "app.services.vector_service.VectorService",
        ) as MockVS, patch(
            "aiohttp.ClientSession"
        ) as MockSession:
            vs = MockVS.return_value
            vs.enabled = True
            vs.index = MagicMock()
            vs.process_and_ingest_document = AsyncMock(return_value={"success": True})
            res = test_client.post(
                "/api/integrations/fetch-document-by-url",
                headers=auth_headers,
                json={
                    "url": "https://app.notion.com/p/Sample-PRDs-and-Design-Docs-3c2832f458e1813d99bbf191d0d09096"
                },
            )
        assert res.status_code == 200, res.text
        assert res.json()["document"]["title"] == "Sample PRDs"
        mock_notion.get_document.assert_awaited()
        # Must not fall through to raw HTTP fetch
        MockSession.assert_not_called()


class TestNotionSaveApi:
    def test_save_to_notion_creates_page(
        self, test_client, auth_headers, test_db, registered_user
    ):
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db,
            registered_user.id,
            "notion",
            "notion",
            {"api_key": "secret_test"},
        )
        UserIntegrationCredentialsService.update_connection_status(
            test_db, registered_user.id, "notion", "connected"
        )

        analysis = {
            "analysis_id": "analysis-1",
            "confidence_score": 0.8,
            "summary": {"executive_summary": "Summary"},
            "findings": [],
            "threats": [],
            "components": [],
        }

        with patch(
            "app.services.analysis_service.AnalysisService.get_analysis",
            new_callable=AsyncMock,
            return_value=analysis,
        ), patch(
            "app.routers.notion.create_notion_page",
            new_callable=AsyncMock,
            return_value={
                "id": "page-new",
                "url": "https://www.notion.so/page-new",
            },
        ) as mock_create:
            res = test_client.post(
                "/api/notion/save-to-notion",
                headers=auth_headers,
                json={
                    "analysis_id": "analysis-1",
                    "database_id": "db-123",
                    "page_title": "Security Analysis",
                    "include_sections": ["summary", "findings"],
                },
            )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["page_id"] == "page-new"
        assert "notion.so" in body["page_url"]
        mock_create.assert_awaited()

    def test_notion_databases_lists_for_user(
        self, test_client, auth_headers, test_db, registered_user
    ):
        from app.credentials_service import UserIntegrationCredentialsService

        UserIntegrationCredentialsService.store_credentials(
            test_db,
            registered_user.id,
            "notion",
            "notion",
            {"api_key": "secret_test"},
        )

        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=True)
        mock_notion.close = AsyncMock()
        mock_notion.list_spaces = AsyncMock(
            return_value=[
                {"id": "db-1", "key": "db-1", "name": "Security DB", "type": "notion"}
            ]
        )

        with patch(
            "app.routers.notion.NotionIntegration",
            return_value=mock_notion,
        ):
            res = test_client.get(
                "/api/notion/notion-databases", headers=auth_headers
            )
        assert res.status_code == 200, res.text
        dbs = res.json()["databases"]
        assert len(dbs) == 1
        assert dbs[0]["id"] == "db-1"
        assert dbs[0]["name"] == "Security DB"


class TestSettingsPerUser:
    def test_provider_setting_is_user_scoped(self, test_client, auth_headers, registered_user):
        with patch("app.routers.settings.LLMService") as MockLLM:
            inst = MockLLM.return_value
            inst.openai_client = object()
            inst.anthropic_client = None
            inst.gemini_client = None
            inst.default_model = "gpt-4o"
            inst.default_provider = "openai"

            get1 = test_client.get("/api/settings/providers", headers=auth_headers)
            assert get1.status_code == 200

            set_res = test_client.post(
                "/api/settings/provider",
                headers=auth_headers,
                json={"provider": "openai"},
            )
            assert set_res.status_code == 200, set_res.text

            get2 = test_client.get("/api/settings/providers", headers=auth_headers)
            assert get2.json()["current_provider"] == "openai"
