"""
End-to-end API journeys for auth, admin users, and knowledge integrations.

These tests exercise the full FastAPI stack with an in-memory DB and mocked
external providers (Notion/Confluence). They do not require a running frontend.
"""

from __future__ import annotations

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.knowledge_integrations import KnowledgeDocument
from app.services.document_classifier import DocumentType

pytestmark = pytest.mark.e2e


def _notion_doc(
    *,
    doc_id: str = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
    title: str = "Security Design Doc",
    content: str = "Full Notion page body for analysis.",
) -> KnowledgeDocument:
    return KnowledgeDocument(
        id=doc_id,
        title=title,
        content=content,
        source_type="notion",
        source_url=f"https://www.notion.so/Page-{doc_id.replace('-', '')}",
        last_modified=datetime(2024, 1, 1),
        metadata={"document_type": "design_doc"},
        tags=["design_doc"],
        document_type=DocumentType.DESIGN_DOC,
        document_metadata=None,
        security_relevance=8,
    )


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
        ), patch(
            "app.services.indexing_service.IndexingService.perform_startup_indexing",
            new_callable=AsyncMock,
            return_value={},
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

            # 5) Persist database scope (parity with Confluence spaces) + reindex kickoff
            put = test_client.put(
                "/api/integrations/notion/spaces",
                json=["db-1"],
            )
            assert put.status_code == 200, put.text
            assert put.json().get("reindex_started") is True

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


class TestE2ENotionParityJourney:
    """
    Full Notion parity journey vs Confluence:
    connect → configure DBs → live search → URL fetch → analyze → save → disconnect.
    """

    def test_notion_connect_search_fetch_analyze_save_disconnect(
        self, test_client, registered_user, test_db
    ):
        from app.models import Document, DocumentType

        login = test_client.post(
            "/api/auth/login",
            json={
                "email": registered_user.email,
                "password": "CorrectHorseBattery9!",
            },
        )
        assert login.status_code == 200

        live_doc = _notion_doc()
        mock_notion = MagicMock()
        mock_notion.authenticate = AsyncMock(return_value=True)
        mock_notion.close = AsyncMock()
        mock_notion.list_spaces = AsyncMock(
            return_value=[
                {
                    "id": "db-sec",
                    "key": "db-sec",
                    "name": "Security DB",
                    "type": "notion",
                    "description": "Notion database",
                }
            ]
        )
        mock_notion.search_documents = AsyncMock(return_value=[live_doc])
        mock_notion.get_document = AsyncMock(return_value=live_doc)

        analysis = {
            "analysis_id": "analysis-notion-e2e",
            "confidence_score": 0.85,
            "summary": {"executive_summary": "E2E Notion summary"},
            "findings": [
                {
                    "title": "Finding",
                    "severity": "high",
                    "description": "Desc",
                    "recommendation": "Fix",
                }
            ],
            "threats": [],
            "components": [],
        }

        stored_doc = Document(
            id=live_doc.id,
            filename=live_doc.title,
            document_type=DocumentType.NOTION,
            content=live_doc.content,
            uploaded_at=datetime(2024, 1, 1),
            size_bytes=len(live_doc.content),
            status="uploaded",
            source_url=live_doc.source_url,
        )

        with patch(
            "app.routers.knowledge_integrations.NotionIntegration",
            return_value=mock_notion,
        ), patch(
            "app.routers.notion.NotionIntegration",
            return_value=mock_notion,
        ), patch(
            "app.services.indexing_service.IndexingService.perform_startup_indexing",
            new_callable=AsyncMock,
            return_value={"total_indexed": 1},
        ), patch(
            "app.services.analysis_service.AnalysisService.get_analysis",
            new_callable=AsyncMock,
            return_value=analysis,
        ), patch(
            "app.routers.notion.create_notion_page",
            new_callable=AsyncMock,
            return_value={
                "id": "page-saved",
                "url": "https://www.notion.so/page-saved",
            },
        ) as mock_create, patch(
            "app.routers.knowledge_integrations.AutoAnalysisService.start_auto_analysis",
            new_callable=AsyncMock,
            return_value={
                "started": True,
                "analysis_id": "analysis-from-notion-fetch",
                "status": "started",
                "message": "Security review started automatically",
            },
        ) as mock_auto, patch(
            "app.routers.analysis.DocumentService.get_document",
            new_callable=AsyncMock,
            return_value=stored_doc,
        ), patch(
            # TestClient waits for background tasks; keep analyze start fast (no LLM / timeout sleep)
            "app.routers.analysis.run_analysis_background",
            new_callable=AsyncMock,
        ), patch(
            "app.routers.analysis._monitor_analysis_timeout",
            new_callable=AsyncMock,
        ), patch(
            "app.services.vector_service.VectorService"
        ) as MockVS:
            # Live search: Pinecone off. Fetch ingest: Pinecone on (mocked).
            vs = MockVS.return_value
            vs.enabled = False
            vs.index = None
            vs.process_and_ingest_document = AsyncMock(
                return_value={"success": True}
            )
            vs.get_document_by_id = AsyncMock(
                return_value={
                    "id": live_doc.id,
                    "content": live_doc.content,
                    "title": live_doc.title,
                    "url": live_doc.source_url,
                    "created_at": "2024-01-01T00:00:00",
                    "document_type": "notion",
                }
            )
            vs.get_document_chunks_by_original_id = AsyncMock(return_value=[])

            # 1) Connect
            connect = test_client.post(
                "/api/integrations/notion/connect",
                json={
                    "integration_type": "notion",
                    "credentials": {"api_key": "secret_e2e"},
                },
            )
            assert connect.status_code == 200, connect.text
            assert connect.json()["connection_status"] == "connected"

            # 2) List databases (spaces)
            spaces = test_client.get("/api/integrations/notion/spaces")
            assert spaces.status_code == 200
            body = spaces.json()
            assert body["total"] == 1
            assert body["spaces"][0]["key"] == "db-sec"

            # 3) Save scope (empty = index all; here we pick one) + reindex
            put = test_client.put(
                "/api/integrations/notion/spaces",
                json=["db-sec"],
            )
            assert put.status_code == 200, put.text
            assert put.json()["reindex_started"] is True
            assert put.json()["spaces"] == ["db-sec"]

            # 4) Live engineering-documents search (Confluence-parity UI path)
            search = test_client.get(
                "/api/integrations/engineering-documents?query=Security&limit=10"
            )
            assert search.status_code == 200, search.text
            results = search.json()["results"]
            assert len(results) >= 1
            assert results[0]["source_type"] == "notion"
            assert "Security Design" in results[0]["title"]
            assert results[0].get("content")
            mock_notion.search_documents.assert_awaited()

            # 5) Document suggestions (live)
            sugg = test_client.get(
                "/api/integrations/document-suggestions?query=Security&limit=5"
            )
            assert sugg.status_code == 200
            suggestions = sugg.json()["suggestions"]
            assert len(suggestions) >= 1
            assert suggestions[0]["title"]

            # 6) POST /search live path
            post_search = test_client.post(
                "/api/integrations/search",
                json={"query": "design", "limit": 10, "integrations": ["notion"]},
            )
            assert post_search.status_code == 200, post_search.text
            assert isinstance(post_search.json(), list)
            assert len(post_search.json()) >= 1

            # 7) Fetch Notion page by URL → ingest + auto-analysis (analysis page path)
            vs.enabled = True
            vs.index = MagicMock()
            fetch = test_client.post(
                "/api/integrations/fetch-document-by-url",
                json={
                    "url": "https://www.notion.so/Workspace/Page-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
                },
            )
            assert fetch.status_code == 200, fetch.text
            fetched = fetch.json()
            assert fetched["success"] is True
            assert fetched["document"]["title"] == "Security Design Doc"
            assert "Full Notion page body" in fetched["document"]["content"]
            assert fetched["document"]["id"] == live_doc.id
            auto = fetched.get("auto_analysis") or {}
            assert auto.get("started") is True
            assert auto.get("analysis_id") == "analysis-from-notion-fetch"
            mock_notion.get_document.assert_awaited()
            mock_auto.assert_awaited()
            vs.process_and_ingest_document.assert_awaited()

            # Ensure SQL catalog ownership so analyze tenancy checks pass
            from app.database import DocumentTable

            existing = (
                test_db.query(DocumentTable)
                .filter(DocumentTable.id == live_doc.id)
                .first()
            )
            if existing is None:
                test_db.add(
                    DocumentTable(
                        id=live_doc.id,
                        filename=live_doc.title[:255],
                        document_type="notion",
                        uploaded_at=datetime.utcnow(),
                        size_bytes=len(live_doc.content or ""),
                        status="uploaded",
                        source_url=live_doc.source_url,
                        user_id=str(registered_user.id),
                    )
                )
                test_db.commit()
            elif not existing.user_id:
                existing.user_id = str(registered_user.id)
                test_db.commit()

            # 8) Start analysis on the Notion doc (same as AnalysisResults)
            start = test_client.post(
                "/api/analysis/analyze",
                json={
                    "document_id": live_doc.id,
                    "analysis_type": "security_review",
                    "options": {},
                },
            )
            assert start.status_code == 200, start.text
            started = start.json()
            assert started["document_id"] == live_doc.id
            assert started["analysis_id"]
            assert started.get("status") in {"pending", "started", "processing"}

            status = test_client.get(
                f"/api/analysis/analyze/{started['analysis_id']}/status"
            )
            assert status.status_code == 200, status.text
            assert status.json()["status"] in {
                "pending",
                "processing",
                "completed",
                "failed",
            }

            # 9) Save-target databases list + save analysis to Notion
            dbs = test_client.get("/api/notion/notion-databases")
            assert dbs.status_code == 200, dbs.text
            assert dbs.json()["databases"][0]["id"] == "db-sec"

            save = test_client.post(
                "/api/notion/save-to-notion",
                json={
                    "analysis_id": "analysis-notion-e2e",
                    "database_id": "db-sec",
                    "page_title": "E2E Security Analysis",
                    "include_sections": ["summary", "findings"],
                },
            )
            assert save.status_code == 200, save.text
            saved = save.json()
            assert saved["page_id"] == "page-saved"
            assert "notion.so" in saved["page_url"]
            mock_create.assert_awaited()

            # 10) Disconnect
            disc = test_client.delete("/api/integrations/notion")
            assert disc.status_code == 200

        listed = test_client.get("/api/integrations")
        names = [i["integration_name"] for i in listed.json().get("integrations", [])]
        assert "notion" not in names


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
        ), patch(
            "app.services.indexing_service.IndexingService.perform_startup_indexing",
            new_callable=AsyncMock,
            return_value={},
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
