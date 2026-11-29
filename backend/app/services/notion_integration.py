"""Notion knowledge-source integration."""

import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

import aiohttp
from app.logging_config import get_logger, log_performance
from app.services.document_classifier import DocumentClassifier
from .integration_base import (
    IntegrationsIntegration,
    KnowledgeDocument,
    provider_http_timeout,
)

logger = get_logger(__name__)


class NotionIntegration(IntegrationsIntegration):
    """Integration with Notion"""
    
    def __init__(self):
        self.session = None
        self.api_key = None
        self.classifier = DocumentClassifier()
        
        logger.info("NotionIntegration initialized", {
            'classifier_initialized': True
        })
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
    
    async def close(self):
        """Close the aiohttp session"""
        if self.session:
            await self.session.close()
            self.session = None

    async def authenticate(self, credentials: Dict[str, str]) -> bool:
        """Authenticate with Notion using API key"""
        logger.info("Starting Notion authentication")
        
        session = None
        try:
            self.api_key = credentials.get('api_key')
            self.selected_databases = [
                NotionIntegration._normalize_notion_id(x) or x
                for x in (credentials.get('selected_databases') or [])
                if x
            ]
            
            if not self.api_key:
                logger.error("Notion authentication failed: missing API key")
                return False
            
            # Create authenticated session
            headers = {
                'Authorization': f'Bearer {self.api_key}',
                'Notion-Version': '2022-06-28',
                'Content-Type': 'application/json'
            }
            
            session = aiohttp.ClientSession(
                headers=headers, timeout=provider_http_timeout()
            )
            
            # Test authentication
            logger.debug("Testing Notion API connection")
            async with session.get('https://api.notion.com/v1/users/me') as response:
                success = response.status == 200
                if success:
                    user_data = await response.json()
                    logger.info(f"Notion authentication successful", {
                        'user_name': user_data.get('name', 'Unknown'),
                        'user_id': user_data.get('id', 'Unknown')
                    })
                    self.session = session  # Only store session if successful
                    session = None  # Don't close the successful session
                else:
                    logger.error(f"Notion authentication failed", {
                        'status': response.status,
                        'error': await response.text()
                    })
                return success
                
        except Exception as e:
            logger.error(f"Notion authentication failed", {
                'error': str(e),
                'error_type': type(e).__name__
            })
            return False
        finally:
            # Clean up session if authentication failed
            if session:
                await session.close()
                session = None

    @staticmethod
    def _normalize_notion_id(raw: Optional[str]) -> str:
        """Normalize Notion UUIDs so dashed/undashed IDs compare equal."""
        s = (raw or "").strip().replace("-", "").lower()
        if len(s) != 32 or any(c not in "0123456789abcdef" for c in s):
            return (raw or "").strip().lower()
        return f"{s[0:8]}-{s[8:12]}-{s[12:16]}-{s[16:20]}-{s[20:32]}"

    def _selected_database_id_set(self) -> set:
        return {
            self._normalize_notion_id(x)
            for x in (getattr(self, "selected_databases", None) or [])
            if x
        }

    async def _page_result_to_document(
        self, result: Dict[str, Any], *, include_body: bool = True
    ) -> Optional[KnowledgeDocument]:
        if result.get("object") != "page":
            return None
        parent = result.get("parent") or {}
        parent_db = parent.get("database_id")
        properties = result.get("properties", {})
        title = self._extract_title(properties)
        content = (
            await self._fetch_blocks_recursive(result["id"]) if include_body else ""
        )
        document_type = self.classifier.classify_document(title, content, title)
        document_metadata = self.classifier.extract_metadata(
            title, content, document_type
        )
        security_relevance = self.classifier.get_document_priority(document_type)
        if self.classifier.is_security_relevant(document_type, document_metadata):
            security_relevance = min(security_relevance + 3, 10)
        return KnowledgeDocument(
            id=result["id"],
            title=title,
            content=content,
            source_type="notion",
            source_url=result.get("url", ""),
            last_modified=datetime.fromisoformat(
                result.get(
                    "last_edited_time", datetime.utcnow().isoformat()
                ).replace("Z", "+00:00")
            ).replace(tzinfo=None),
            metadata={
                "created_time": result.get("created_time", ""),
                "parent_id": parent_db or parent.get("page_id", ""),
                "document_type": document_type.value,
            },
            tags=self._extract_tags_from_properties(properties)
            + [document_type.value],
            document_type=document_type,
            document_metadata=document_metadata,
            security_relevance=security_relevance,
        )

    async def _query_database_pages(
        self, database_id: str, limit: int
    ) -> List[Dict[str, Any]]:
        """Paginate Notion database query API for pages in a selected database."""
        pages: List[Dict[str, Any]] = []
        cursor = None
        db_id = self._normalize_notion_id(database_id) or database_id
        while len(pages) < limit:
            payload: Dict[str, Any] = {
                "page_size": min(100, limit - len(pages)),
            }
            if cursor:
                payload["start_cursor"] = cursor
            async with self.session.post(
                f"https://api.notion.com/v1/databases/{db_id}/query",
                json=payload,
            ) as response:
                if response.status != 200:
                    logger.error(
                        "Notion database query failed",
                        {
                            "database_id": db_id,
                            "status": response.status,
                            "error": await response.text(),
                        },
                    )
                    break
                data = await response.json()
            for item in data.get("results", []):
                if item.get("object") == "page":
                    pages.append(item)
                    if len(pages) >= limit:
                        break
            if not data.get("has_more"):
                break
            cursor = data.get("next_cursor")
            if not cursor:
                break
        return pages

    @log_performance("notion_search")
    async def search_documents(
        self, query: str, limit: int = 50, *, include_body: bool = True
    ) -> List[KnowledgeDocument]:
        """Search Notion pages. Selected databases use /databases/{id}/query (parity with spaces)."""
        if not self.session:
            logger.warning("Notion search attempted without authentication")
            return []

        selected = self._selected_database_id_set()
        q = (query or "").strip().lower()
        documents: List[KnowledgeDocument] = []
        sem = asyncio.Semaphore(5)

        async def _build(result: Dict[str, Any]) -> Optional[KnowledgeDocument]:
            async with sem:
                doc = await self._page_result_to_document(
                    result, include_body=include_body
                )
                if not doc:
                    return None
                if q and q not in (doc.title or "").lower() and q not in (doc.content or "").lower():
                    return None
                return doc

        try:
            # Resolve which databases to crawl. Empty selection = index ALL shared DBs.
            db_ids = list(selected)
            if not db_ids:
                try:
                    all_spaces = await self.list_spaces()
                    db_ids = [
                        self._normalize_notion_id(s.get("key") or s.get("id") or "")
                        for s in all_spaces
                        if (s.get("key") or s.get("id"))
                    ]
                    db_ids = [d for d in db_ids if d]
                    logger.info(
                        "Notion indexing all shared databases by default",
                        {"database_count": len(db_ids)},
                    )
                except Exception as list_err:
                    logger.warning(f"Failed to list Notion databases for default index: {list_err}")

            if db_ids:
                per_db = max(1, limit // max(1, len(db_ids)))
                page_rows: List[Dict[str, Any]] = []
                for db_id in db_ids:
                    remaining = limit - len(page_rows)
                    if remaining <= 0:
                        break
                    page_rows.extend(
                        await self._query_database_pages(
                            db_id, min(per_db + 5, remaining)
                        )
                    )
                built = await asyncio.gather(*[_build(r) for r in page_rows[: limit * 2]])
                for doc in built:
                    if doc is not None:
                        documents.append(doc)
                        if len(documents) >= limit:
                            break
                # Also pull shared pages not parented by a database (workspace / page trees)
                if len(documents) < limit:
                    extra = await self._global_page_search(
                        query=query or "",
                        limit=limit - len(documents),
                        exclude_ids={d.id for d in documents},
                        build=_build,
                    )
                    documents.extend(extra)
                logger.info(
                    "Notion database-query search completed",
                    {
                        "documents_found": len(documents),
                        "databases": len(db_ids),
                        "scoped": bool(selected),
                        "search_query": query,
                    },
                )
                return documents[:limit]

            # No databases shared: fall back to global page search only
            documents = await self._global_page_search(
                query=query or "",
                limit=limit,
                exclude_ids=set(),
                build=_build,
            )
            logger.info(
                "Notion search completed (global only)",
                {"documents_found": len(documents), "search_query": query},
            )
            return documents[:limit]
        except Exception as e:
            logger.error(
                "Notion search failed",
                {"error": str(e), "error_type": type(e).__name__, "query": query},
            )
            return []

    async def _global_page_search(
        self,
        query: str,
        limit: int,
        exclude_ids: set,
        build,
    ) -> List[KnowledgeDocument]:
        """Global Notion page search (shared pages), skipping already-collected ids."""
        documents: List[KnowledgeDocument] = []
        cursor = None
        page_filter = {"property": "object", "value": "page"}
        while len(documents) < limit:
            payload: Dict[str, Any] = {
                "query": query or "",
                "page_size": min(100, max(1, limit - len(documents))),
                "filter": page_filter,
                "sort": {
                    "direction": "descending",
                    "timestamp": "last_edited_time",
                },
            }
            if cursor:
                payload["start_cursor"] = cursor

            async with self.session.post(
                "https://api.notion.com/v1/search", json=payload
            ) as response:
                if response.status != 200:
                    logger.error(
                        "Notion search failed",
                        {"status": response.status, "error": await response.text()},
                    )
                    break
                data = await response.json()

            results = [
                r
                for r in data.get("results", [])
                if r.get("id") not in exclude_ids
            ]
            built = await asyncio.gather(*[build(r) for r in results])
            for doc in built:
                if doc is not None:
                    documents.append(doc)
                    exclude_ids.add(doc.id)
                    if len(documents) >= limit:
                        break

            if not data.get("has_more"):
                break
            cursor = data.get("next_cursor")
            if not cursor:
                break
        return documents[:limit]

    async def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Get specific Notion page with full block content."""
        if not self.session:
            return None
        try:
            page_id = self._normalize_notion_id(document_id) or document_id
            url = f"https://api.notion.com/v1/pages/{page_id}"
            async with self.session.get(url) as response:
                if response.status != 200:
                    return None
                data = await response.json()
                return await self._page_result_to_document(data)
        except Exception as e:
            logger.error(f"Failed to get Notion document: {e}")
            return None

    async def list_spaces(self) -> List[Dict[str, Any]]:
        """List Notion databases (scope equivalent to Confluence spaces)."""
        if not self.session:
            return []
        spaces: List[Dict[str, Any]] = []
        cursor = None
        try:
            while True:
                payload: Dict[str, Any] = {
                    "filter": {"property": "object", "value": "database"},
                    "page_size": 100,
                }
                if cursor:
                    payload["start_cursor"] = cursor
                async with self.session.post(
                    "https://api.notion.com/v1/search", json=payload
                ) as response:
                    if response.status != 200:
                        logger.error(
                            "Notion list databases failed",
                            {"status": response.status, "error": await response.text()},
                        )
                        break
                    data = await response.json()
                for item in data.get("results", []):
                    title = "Untitled"
                    title_arr = item.get("title") or []
                    if title_arr and isinstance(title_arr, list):
                        title = "".join(
                            t.get("plain_text", "") for t in title_arr
                        ) or title
                    spaces.append(
                        {
                            "id": item.get("id", ""),
                            "key": item.get("id", ""),
                            "name": title,
                            "type": "notion",
                            "description": "Notion database",
                        }
                    )
                if not data.get("has_more"):
                    break
                cursor = data.get("next_cursor")
                if not cursor:
                    break
            return spaces
        except Exception as e:
            logger.error(f"Failed to list Notion databases: {e}")
            return []

    def _extract_title(self, properties: Dict) -> str:
        """Extract title from Notion properties."""
        for key in ("Name", "Title", "title", "Page"):
            title_prop = properties.get(key)
            if title_prop and title_prop.get("title"):
                parts = title_prop["title"]
                if parts:
                    return "".join(p.get("plain_text", "") for p in parts) or "Untitled"
        for prop_data in properties.values():
            if prop_data.get("type") == "title" and prop_data.get("title"):
                return (
                    "".join(p.get("plain_text", "") for p in prop_data["title"])
                    or "Untitled"
                )
        return "Untitled"

    async def _fetch_blocks_recursive(
        self, block_id: str, depth: int = 0, max_depth: int = 8
    ) -> str:
        """Fetch and flatten Notion block children into plain text."""
        if not self.session or depth > max_depth:
            return ""
        lines: List[str] = []
        cursor = None
        try:
            while True:
                url = f"https://api.notion.com/v1/blocks/{block_id}/children"
                params: Dict[str, Any] = {"page_size": 100}
                if cursor:
                    params["start_cursor"] = cursor
                async with self.session.get(url, params=params) as response:
                    if response.status != 200:
                        break
                    data = await response.json()
                for block in data.get("results", []):
                    text = self._block_to_text(block)
                    if text:
                        lines.append(text)
                    if block.get("has_children"):
                        child = await self._fetch_blocks_recursive(
                            block["id"], depth + 1, max_depth
                        )
                        if child:
                            lines.append(child)
                if not data.get("has_more"):
                    break
                cursor = data.get("next_cursor")
                if not cursor:
                    break
        except Exception as e:
            logger.debug(f"Notion block fetch failed for {block_id}: {e}")
        return "\n".join(lines)

    def _rich_text_plain(self, rich_text: List[Dict[str, Any]]) -> str:
        return "".join(t.get("plain_text", "") for t in (rich_text or []))

    def _block_to_text(self, block: Dict[str, Any]) -> str:
        btype = block.get("type")
        if not btype:
            return ""
        body = block.get(btype) or {}
        if btype in (
            "paragraph",
            "heading_1",
            "heading_2",
            "heading_3",
            "bulleted_list_item",
            "numbered_list_item",
            "quote",
            "callout",
            "toggle",
        ):
            return self._rich_text_plain(body.get("rich_text", []))
        if btype == "code":
            return self._rich_text_plain(body.get("rich_text", []))
        if btype == "to_do":
            prefix = "[x] " if body.get("checked") else "[ ] "
            return prefix + self._rich_text_plain(body.get("rich_text", []))
        if btype == "table_row":
            cells = body.get("cells") or []
            return " | ".join(self._rich_text_plain(c) for c in cells)
        return ""

    def _extract_tags_from_properties(self, properties: Dict) -> List[str]:
        """Extract tags from Notion properties."""
        tags = []
        for _prop_name, prop_data in properties.items():
            if prop_data.get("type") == "multi_select":
                tags.extend([tag["name"] for tag in prop_data.get("multi_select", [])])
            elif prop_data.get("type") == "select" and prop_data.get("select"):
                tags.append(prop_data["select"]["name"])
        return tags

