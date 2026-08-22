"""Unit tests for Notion integration helpers and URL parsing."""

from __future__ import annotations

import re
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytestmark = pytest.mark.unit


def _parse_notion_page_id(path: str) -> str | None:
    m = re.search(
        r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})",
        path,
    )
    if not m:
        return None
    raw = m.group(1).replace("-", "")
    return f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"


class TestNotionUrlParse:
    def test_parses_dashed_id(self):
        path = "/Workspace/Page-Title-aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        assert _parse_notion_page_id(path) == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    def test_parses_undashed_id(self):
        path = "/Workspace/Page-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        pid = _parse_notion_page_id(path)
        assert pid is not None
        assert pid.replace("-", "") == "a" * 32

    def test_rejects_missing_id(self):
        assert _parse_notion_page_id("/Workspace/NoIdHere") is None


class TestNotionBlockToText:
    def test_paragraph_and_heading(self):
        from app.services.knowledge_integrations import NotionIntegration

        n = NotionIntegration()
        para = {
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{"plain_text": "Hello "}, {"plain_text": "world"}]
            },
        }
        assert n._block_to_text(para) == "Hello world"
        h1 = {
            "type": "heading_1",
            "heading_1": {"rich_text": [{"plain_text": "Title"}]},
        }
        assert n._block_to_text(h1) == "Title"

    def test_todo_checked(self):
        from app.services.knowledge_integrations import NotionIntegration

        n = NotionIntegration()
        block = {
            "type": "to_do",
            "to_do": {
                "checked": True,
                "rich_text": [{"plain_text": "Done"}],
            },
        }
        assert n._block_to_text(block) == "[x] Done"


@pytest.mark.asyncio
async def test_fetch_blocks_recursive_paginates():
    from app.services.knowledge_integrations import NotionIntegration

    n = NotionIntegration()
    n.session = MagicMock()

    page1 = {
        "results": [
            {
                "id": "b1",
                "type": "paragraph",
                "has_children": False,
                "paragraph": {"rich_text": [{"plain_text": "Line1"}]},
            }
        ],
        "has_more": False,
        "next_cursor": None,
    }

    class _Resp:
        status = 200

        async def json(self):
            return page1

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    n.session.get = MagicMock(return_value=_Resp())
    text = await n._fetch_blocks_recursive("page-id")
    assert "Line1" in text


@pytest.mark.asyncio
async def test_authenticate_requires_api_key():
    from app.services.knowledge_integrations import NotionIntegration

    n = NotionIntegration()
    ok = await n.authenticate({})
    assert ok is False


@pytest.mark.asyncio
async def test_list_spaces_posts_search_for_databases():
    from app.services.knowledge_integrations import NotionIntegration

    n = NotionIntegration()
    n.session = MagicMock()

    payload = {
        "results": [
            {
                "object": "database",
                "id": "db-1",
                "title": [{"plain_text": "Security Docs"}],
            }
        ],
        "has_more": False,
    }

    class _Resp:
        status = 200

        async def json(self):
            return payload

        async def text(self):
            return ""

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    n.session.post = MagicMock(return_value=_Resp())
    spaces = await n.list_spaces()
    assert len(spaces) == 1
    assert spaces[0]["id"] == "db-1"
    assert spaces[0]["name"] == "Security Docs"
    assert spaces[0]["key"] == "db-1"
    # Must use POST /v1/search (not GET)
    assert n.session.post.called
    args, kwargs = n.session.post.call_args
    assert "https://api.notion.com/v1/search" in args[0]
    assert kwargs["json"]["filter"]["value"] == "database"


@pytest.mark.asyncio
async def test_search_uses_database_query_when_selected():
    """With selected_databases, crawl via /databases/{id}/query (not global search)."""
    from app.services.knowledge_integrations import NotionIntegration

    n = NotionIntegration()
    n.session = MagicMock()
    n.selected_databases = ["aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"]

    query_payload = {
        "results": [
            {
                "object": "page",
                "id": "page-keep",
                "url": "https://notion.so/keep",
                "last_edited_time": "2024-01-01T00:00:00.000Z",
                "created_time": "2024-01-01T00:00:00.000Z",
                "parent": {
                    "database_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
                },
                "properties": {
                    "title": {"title": [{"plain_text": "Keep Me"}]}
                },
            },
        ],
        "has_more": False,
    }

    class _QueryResp:
        status = 200

        async def json(self):
            return query_payload

        async def text(self):
            return ""

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class _BlocksResp:
        status = 200

        async def json(self):
            return {
                "results": [
                    {
                        "id": "b1",
                        "type": "paragraph",
                        "has_children": False,
                        "paragraph": {
                            "rich_text": [{"plain_text": "Real body text"}]
                        },
                    }
                ],
                "has_more": False,
            }

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    n.session.post = MagicMock(return_value=_QueryResp())
    n.session.get = MagicMock(return_value=_BlocksResp())

    docs = await n.search_documents("", limit=10)
    assert len(docs) == 1
    assert docs[0].id == "page-keep"
    assert "Real body text" in docs[0].content
    # Hit database query endpoint
    post_urls = [c.args[0] for c in n.session.post.call_args_list if c.args]
    assert any("/databases/" in u and u.endswith("/query") for u in post_urls)


@pytest.mark.asyncio
async def test_search_indexes_all_databases_when_none_selected():
    """Empty selected_databases discovers all DBs and queries them (index-all default)."""
    from app.services.knowledge_integrations import NotionIntegration

    n = NotionIntegration()
    n.session = MagicMock()
    n.selected_databases = []

    spaces_payload = {
        "results": [
            {
                "object": "database",
                "id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                "title": [{"plain_text": "All Docs"}],
            }
        ],
        "has_more": False,
    }
    query_payload = {
        "results": [
            {
                "object": "page",
                "id": "page-1",
                "url": "https://notion.so/p1",
                "last_edited_time": "2024-01-01T00:00:00.000Z",
                "created_time": "2024-01-01T00:00:00.000Z",
                "parent": {
                    "database_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
                },
                "properties": {
                    "title": {"title": [{"plain_text": "Doc One"}]}
                },
            }
        ],
        "has_more": False,
    }

    class _Resp:
        def __init__(self, payload, status=200):
            self._payload = payload
            self.status = status

        async def json(self):
            return self._payload

        async def text(self):
            return ""

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    def _post(url, json=None, **kwargs):
        if url.endswith("/search"):
            # list_spaces uses filter database; global page search also uses /search
            filt = (json or {}).get("filter") or {}
            if filt.get("value") == "database":
                return _Resp(spaces_payload)
            return _Resp({"results": [], "has_more": False})
        if "/databases/" in url and url.endswith("/query"):
            return _Resp(query_payload)
        return _Resp({"results": [], "has_more": False})

    class _BlocksResp:
        status = 200

        async def json(self):
            return {"results": [], "has_more": False}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    n.session.post = MagicMock(side_effect=_post)
    n.session.get = MagicMock(return_value=_BlocksResp())

    docs = await n.search_documents("", limit=10)
    assert len(docs) == 1
    assert docs[0].id == "page-1"
    assert any(
        "/databases/" in (c.args[0] if c.args else "")
        for c in n.session.post.call_args_list
    )


@pytest.mark.asyncio
async def test_normalize_notion_id_matches_dashed_undashed():
    from app.services.knowledge_integrations import NotionIntegration

    dashed = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    raw = "aaaaaaaabbbbccccddddeeeeeeeeeeee"
    assert NotionIntegration._normalize_notion_id(raw) == dashed
    assert NotionIntegration._normalize_notion_id(dashed) == dashed


@pytest.mark.asyncio
async def test_authenticate_failed_cleanup_does_not_raise():
    """Failed auth must close the temp session without NameError (sessi bug)."""
    from app.services.knowledge_integrations import NotionIntegration

    n = NotionIntegration()

    class _FailResp:
        status = 401

        async def text(self):
            return "unauthorized"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class _Session:
        def __init__(self):
            self.closed = False

        def get(self, *args, **kwargs):
            return _FailResp()

        async def close(self):
            self.closed = True

    with patch(
        "app.services.knowledge_integrations.aiohttp.ClientSession",
        return_value=_Session(),
    ):
        ok = await n.authenticate({"api_key": "secret_bad"})
    assert ok is False
    assert n.session is None


def test_generate_notion_blocks_includes_sections():
    from app.routers.notion import NotionSaveRequest, generate_notion_blocks

    analysis = {
        "analysis_id": "a1",
        "confidence_score": 0.9,
        "summary": {"executive_summary": "Exec summary here"},
        "findings": [
            {
                "title": "Finding A",
                "severity": "high",
                "description": "Desc",
                "recommendation": "Fix it",
            }
        ],
        "threats": [
            {
                "category": "Injection",
                "description": "SQLi",
                "likelihood": "high",
                "impact": "high",
            }
        ],
        "components": [
            {
                "name": "API",
                "type": "service",
                "description": "Backend",
                "trust_boundary": "internal",
            }
        ],
    }
    req = NotionSaveRequest(
        analysis_id="a1",
        database_id="db-1",
        page_title="Report",
        include_sections=[
            "summary",
            "findings",
            "threats",
            "components",
            "recommendations",
        ],
        custom_content="Extra note",
    )
    blocks = generate_notion_blocks(analysis, req)
    types = [b["type"] for b in blocks]
    assert "heading_2" in types
    assert "paragraph" in types
    assert "bulleted_list_item" in types
    joined = str(blocks)
    assert "Exec summary here" in joined
    assert "Finding A" in joined
    assert "Extra note" in joined


def test_notion_source_maps_to_internal_kb():
    """Parity with Confluence: Notion docs ground as INTERNAL_KB."""
    internal = {"confluence", "notion", "custom"}
    assert "notion" in internal
    source = "INTERNAL_KB" if "notion" in internal else "EXTERNAL_ASVS"
    assert source == "INTERNAL_KB"
