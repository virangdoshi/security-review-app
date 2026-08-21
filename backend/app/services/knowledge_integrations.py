"""
Integrations Services
Integrates with Notion and Confluence
"""

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import asyncio
import aiohttp
from app.database import IntegrationStateTable, get_db
from app.logging_config import get_logger, log_performance
from app.services.document_classifier import (DocumentClassifier,
                                              DocumentMetadata, DocumentType)
from app.services.vector_service import VectorService

logger = get_logger(__name__)


def _provider_http_timeout() -> aiohttp.ClientTimeout:
    """Bound outbound Confluence/Notion calls so UI list endpoints cannot hang."""
    connect = float(os.getenv("HTTP_CONNECT_TIMEOUT", "5"))
    read = float(os.getenv("INTEGRATION_HTTP_READ_TIMEOUT", "15"))
    return aiohttp.ClientTimeout(sock_connect=connect, total=connect + read)


@dataclass
class KnowledgeDocument:
    """Represents a document from integrations"""
    id: str
    title: str
    content: str
    source_type: str
    source_url: str
    last_modified: datetime
    metadata: Dict[str, Any]
    tags: List[str]
    document_type: DocumentType = DocumentType.UNKNOWN
    document_metadata: Optional[DocumentMetadata] = None
    security_relevance: int = 0  # 0-10 score for security relevance

class IntegrationsIntegration(ABC):
    """Abstract base class for integrations"""
    
    @abstractmethod
    async def authenticate(self, credentials: Dict[str, str]) -> bool:
        """Authenticate with the integrations"""
    
    @abstractmethod
    async def search_documents(
        self, query: str, limit: int = 50, *, include_body: bool = True
    ) -> List[KnowledgeDocument]:
        """Search for documents in the integrations"""
    
    @abstractmethod
    async def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Get a specific document by ID"""
    
    @abstractmethod
    async def list_spaces(self) -> List[Dict[str, Any]]:
        """List available spaces/workspaces"""

class ConfluenceIntegration(IntegrationsIntegration):
    """Integration with Atlassian Confluence"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.session = None
        self.auth_token = None
        self.classifier = DocumentClassifier()
    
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
        """Authenticate with Confluence using API token"""
        logger.info("Starting Confluence authentication", {
            'username': credentials.get('username'),
            'base_url': self.base_url
        })
        
        session = None
        try:
            self.auth_token = credentials.get('api_token')
            username = credentials.get('username')
            
            if not self.auth_token or not username:
                logger.error("Confluence authentication failed: missing credentials", {
                    'has_auth_token': bool(self.auth_token),
                    'has_username': bool(username),
                    'base_url': self.base_url
                })
                return False

            self.selected_spaces = list(credentials.get("selected_spaces") or [])
            
            # Create authenticated session
            auth_string = f"{username}:{self.auth_token}"
            import base64
            encoded_auth = base64.b64encode(auth_string.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {encoded_auth}',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
            
            session = aiohttp.ClientSession(
                headers=headers, timeout=_provider_http_timeout()
            )
            
            # Test authentication
            logger.debug("Testing Confluence API connection")
            test_url = f"{self.base_url}/wiki/rest/api/user/current"
            async with session.get(test_url) as response:
                success = response.status == 200
                logger.info(f"Confluence authentication result: {success}", {
                    'status_code': response.status,
                    'url': test_url,
                    'username': username
                })
                if success:
                    self.session = session  # Only store session if successful
                    session = None  # Don't close the successful session
                else:
                    error_text = await response.text()
                    logger.warning(f"Confluence API test failed", {
                        'status_code': response.status,
                        'error': error_text,
                        'url': test_url
                    })
                return success
                
        except Exception as e:
            logger.error(f"Confluence authentication failed", {
                'error': str(e),
                'error_type': type(e).__name__,
                'username': credentials.get('username')
            })
            return False
        finally:
            # Clean up session if authentication failed
            if session:
                await session.close()
                session = None
    
    async def search_documents(
        self, query: str, limit: int = 50, *, include_body: bool = True
    ) -> List[KnowledgeDocument]:
        """Search Confluence pages. Empty query lists recent pages (CQL type=page), not text ~ \"\"."""
        logger.info(f"Confluence search called with query: '{query}', limit: {limit}")
        
        if not self.session:
            logger.warning("Confluence search attempted without authentication session")
            return []
        
        try:
            search_url = f"{self.base_url}/wiki/rest/api/content/search"
            q = (query or "").strip()
            selected_spaces = [
                str(s).strip()
                for s in (getattr(self, "selected_spaces", None) or [])
                if str(s).strip()
            ]
            if q:
                safe = q.replace("\\", "\\\\").replace('"', '\\"')
                cql = f'text ~ "{safe}" and type=page'
            else:
                # Broad listing for startup / sync indexing (empty full-text matches poorly in CQL)
                cql = "type=page order by lastModified desc"
            if selected_spaces:
                # Scope to configured spaces (parity with Notion selected_databases)
                if len(selected_spaces) == 1:
                    cql = f'({cql}) and space = "{selected_spaces[0]}"'
                else:
                    space_clause = " or ".join(
                        f'space = "{s.replace(chr(34), "")}"' for s in selected_spaces
                    )
                    cql = f"({cql}) and ({space_clause})"
            
            documents: List[KnowledgeDocument] = []
            start = 0
            # With body.storage expanded, Confluence caps each response (often 50); page until `limit`.
            page_size = 50
            expand = (
                "space,version,body.storage" if include_body else "space,version"
            )
            
            while len(documents) < limit:
                batch_limit = min(page_size, limit - len(documents))
                params = {
                    "cql": cql,
                    "limit": batch_limit,
                    "start": start,
                    "expand": expand,
                }
                
                logger.info(f"Making Confluence search request to: {search_url} start={start}")
                
                async with self.session.get(search_url, params=params) as response:
                    logger.info(f"Confluence search response status: {response.status}")
                    
                    if response.status != 200:
                        body = await response.text()
                        logger.warning(
                            "Confluence search failed with status: %s body=%s",
                            response.status,
                            body[:500],
                        )
                        if start == 0:
                            # Fallback without order clause (some deployments reject order by)
                            if "order by" in cql.lower():
                                cql = cql.split(" order by ")[0]
                                if selected_spaces and "space =" not in cql.lower():
                                    # rebuild without order but keep space filter
                                    if q:
                                        safe = q.replace("\\", "\\\\").replace('"', '\\"')
                                        base = f'text ~ "{safe}" and type=page'
                                    else:
                                        base = "type=page"
                                    if len(selected_spaces) == 1:
                                        cql = f'({base}) and space = "{selected_spaces[0]}"'
                                    else:
                                        space_clause = " or ".join(
                                            f'space = "{s.replace(chr(34), "")}"'
                                            for s in selected_spaces
                                        )
                                        cql = f"({base}) and ({space_clause})"
                                else:
                                    cql = "type=page" if not selected_spaces else cql
                                continue
                        return documents if documents else []
                    
                    data = await response.json()
                    results = data.get("results", [])
                    logger.info(f"Confluence search returned {len(results)} results (start={start})")
                    
                    if not results:
                        break

                    for result in results:
                        content = result.get('body', {}).get('storage', {}).get('value', '')
                        space_key = result.get('space', {}).get('key', '')
                        clean_content = self._clean_html(content)

                        document_type = self.classifier.classify_document(
                            result['title'],
                            clean_content,
                            result.get('title', ''),
                        )
                        document_metadata = self.classifier.extract_metadata(
                            result['title'],
                            clean_content,
                            document_type,
                        )

                        security_relevance = self.classifier.get_document_priority(document_type)
                        if self.classifier.is_security_relevant(document_type, document_metadata):
                            security_relevance = min(security_relevance + 3, 10)

                        rid = str(result['id'])
                        doc = KnowledgeDocument(
                            id=rid,
                            title=result['title'],
                            content=clean_content,
                            source_type='confluence',
                            source_url=f"{self.base_url}/pages/viewpage.action?pageId={rid}",
                            last_modified=datetime.fromisoformat(
                                result.get('version', {}).get('when', datetime.utcnow().isoformat())
                            ),
                            metadata={
                                'space_key': space_key,
                                'author': result.get('version', {}).get('by', {}).get('displayName', ''),
                                'version': result.get('version', {}).get('number', 1),
                                'document_type': document_type.value,
                                'document_metadata': document_metadata.__dict__,
                            },
                            tags=self._extract_tags(clean_content) + [document_type.value],
                            document_type=document_type,
                            document_metadata=document_metadata,
                            security_relevance=security_relevance,
                        )
                        documents.append(doc)

                    start += len(results)
                    if len(results) < batch_limit:
                        break

            return documents

        except Exception as e:
            print(f"Confluence search failed: {e}")
            return []
    
    @log_performance("confluence_get_document")
    async def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Get specific Confluence page"""
        if not self.session:
            logger.warning("Confluence get_document attempted without authentication")
            return None
        
        logger.debug(f"Getting Confluence document", {
            'document_id': document_id
        })
        
        try:
            url = f"{self.base_url}/wiki/rest/api/content/{document_id}"
            params = {'expand': 'space,version,body.storage'}
            
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    logger.warning(f"Failed to get Confluence document", {
                        'document_id': document_id,
                        'status': response.status
                    })
                    return None
                
                data = await response.json()
                
                content = data.get('body', {}).get('storage', {}).get('value', '')
                clean_content = self._clean_html(content)
                
                # Classify document and extract metadata
                document_type = self.classifier.classify_document(
                    data['title'], 
                    clean_content, 
                    data.get('title', '')
                )
                document_metadata = self.classifier.extract_metadata(
                    data['title'], 
                    clean_content, 
                    document_type
                )
                
                # Calculate security relevance
                security_relevance = self.classifier.get_document_priority(document_type)
                if self.classifier.is_security_relevant(document_type, document_metadata):
                    security_relevance = min(security_relevance + 3, 10)
                
                doc = KnowledgeDocument(
                    id=data['id'],
                    title=data['title'],
                    content=clean_content,
                    source_type='confluence',
                    source_url=f"{self.base_url}/pages/viewpage.action?pageId={data['id']}",
                    last_modified=datetime.fromisoformat(
                        data.get('version', {}).get('when', datetime.utcnow().isoformat())
                    ),
                    metadata={
                        'space_key': data.get('space', {}).get('key', ''),
                        'author': data.get('version', {}).get('by', {}).get('displayName', ''),
                        'version': data.get('version', {}).get('number', 1),
                        'document_type': document_type.value,
                        'document_metadata': document_metadata.__dict__
                    },
                    tags=self._extract_tags(clean_content) + [document_type.value],
                    document_type=document_type,
                    document_metadata=document_metadata,
                    security_relevance=security_relevance
                )
                
                logger.debug(f"Confluence document retrieved", {
                    'document_id': document_id,
                    'title': doc.title,
                    'document_type': doc.document_type.value,
                    'security_relevance': doc.security_relevance
                })
                
                return doc
                
        except Exception as e:
            logger.error(f"Failed to get Confluence document", {
                'document_id': document_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            return None
    
    async def list_spaces(self) -> List[Dict[str, Any]]:
        """List Confluence spaces"""
        if not self.session:
            return []
        
        try:
            url = f"{self.base_url}/wiki/rest/api/space"
            async with self.session.get(url) as response:
                if response.status != 200:
                    return []
                
                data = await response.json()
                spaces = []
                
                for space in data.get('results', []):
                    spaces.append({
                        'id': space['key'],
                        'name': space['name'],
                        'type': space.get('type', 'global'),
                        'description': space.get('description', {}).get('plain', {}).get('value', '')
                    })
                
                return spaces
                
        except Exception as e:
            print(f"Failed to list Confluence spaces: {e}")
            return []
    
    def _clean_html(self, html_content: str) -> str:
        """Remove HTML tags from content"""
        import re

        # Simple HTML tag removal
        clean = re.sub(r'<[^>]+>', '', html_content)
        return clean.strip()
    
    def _extract_tags(self, content: str) -> List[str]:
        """Extract security-related tags from content"""
        security_keywords = [
            'security', 'authentication', 'authorization', 'encryption',
            'password', 'token', 'jwt', 'oauth', 'sso', 'mfa',
            'vulnerability', 'threat', 'risk', 'compliance',
            'gdpr', 'soc2', 'iso27001', 'pci-dss'
        ]
        
        content_lower = content.lower()
        tags = []
        
        for keyword in security_keywords:
            if keyword in content_lower:
                tags.append(keyword)
        
        return tags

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
                headers=headers, timeout=_provider_http_timeout()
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


class IntegrationsManager:
    """Manages multiple integrations with persistence and vectorization"""
    
    def __init__(self):
        self.integrations: Dict[str, IntegrationsIntegration] = {}
        self.vector_service = None
        # Note: Call async_init() after event loop is running to load integrations
    
    async def async_init(self):
        """Initialize asynchronously - call after event loop is running"""
        await self._load_active_integrations_from_db()
        # Initialize vector service for document indexing
        await self._init_vector_service()
    
    async def cleanup(self):
        """Cleanup all integration resources - call during shutdown"""
        logger.info("Cleaning up integration resources...")
        for name, integration in self.integrations.items():
            try:
                if hasattr(integration, 'close'):
                    await integration.close()
                    logger.debug(f"Closed integration: {name}")
            except Exception as e:
                logger.error(f"Error closing integration {name}: {e}")
        self.integrations.clear()
        logger.info("Integration cleanup completed")
    
    async def add_integration(self, name: str, integration: IntegrationsIntegration):
        """Add a new integration and persist its state"""
        self.integrations[name] = integration
        # Persist integration state to database
        await self._save_integration_state(name, integration)
    
    async def get_integration(self, name: str) -> Optional[IntegrationsIntegration]:
        """Get an integration by name"""
        return self.integrations.get(name)
    
    async def _save_integration_state(self, name: str, integration: IntegrationsIntegration):
        """Save integration state to database"""
        try:
            db = next(get_db())
            try:
                class_to_slug = {
                    "ConfluenceIntegration": "confluence",
                    "NotionIntegration": "notion",
                }
                type_slug = class_to_slug.get(
                    integration.__class__.__name__,
                    integration.__class__.__name__.lower().replace("integration", ""),
                )
                # Prefer slug from scoped name when present
                from app.integration_scope import parse_scoped_integration_name

                parsed = parse_scoped_integration_name(name)
                if parsed:
                    type_slug = parsed[1]

                existing = db.query(IntegrationStateTable).filter(
                    IntegrationStateTable.integration_name == name
                ).first()
                
                if existing:
                    existing.is_active = True
                    existing.last_connected = datetime.utcnow()
                    existing.integration_type = type_slug
                else:
                    state = IntegrationStateTable(
                        integration_name=name,
                        integration_type=type_slug,
                        is_active=True,
                        last_connected=datetime.utcnow(),
                        document_count=0,
                        sync_status="pending",
                        integration_metadata={}
                    )
                    db.add(state)
                
                db.commit()
                logger.info(f"Saved integration state for {name}")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Failed to save integration state for {name}: {e}")
    
    async def _load_active_integrations_from_db(self):
        """Load active integrations from database and reconnect them"""
        try:
            db = next(get_db())
            try:
                # Get all active integration states
                states = db.query(IntegrationStateTable).filter(
                    IntegrationStateTable.is_active == True
                ).all()
                
                for state in states:
                    try:
                        # Recreate integration object based on type
                        integration = await self._create_integration_from_state(state)
                        if integration:
                            # Try to authenticate using stored credentials
                            await self._authenticate_integration(state.integration_name, integration)
                            self.integrations[state.integration_name] = integration
                            logger.info(f"Loaded and connected integration: {state.integration_name}")
                        else:
                            logger.warning(f"Failed to create integration: {state.integration_name}")
                    except Exception as e:
                        logger.error(f"Failed to load integration {state.integration_name}: {e}")
                
                logger.info(f"Loaded {len(self.integrations)} integrations from database")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Failed to load integrations from database: {e}")
    
    async def _init_vector_service(self):
        """Initialize vector service for document indexing"""
        try:
            self.vector_service = VectorService()
            if self.vector_service.enabled:
                logger.info("Vector service initialized for document indexing")
            else:
                logger.warning("Vector service not available - document indexing will be limited")
        except Exception as e:
            logger.error(f"Failed to initialize vector service: {e}")
            self.vector_service = None
    
    async def index_document_with_vectorization(
        self, document: KnowledgeDocument, namespace: str = "integrations"
    ) -> Tuple[bool, bool]:
        """
        Index a document with full vectorization including image processing.

        Returns:
            (True, True) if vectors already exist for this document id in the namespace (skipped).
            (True, False) if ingestion succeeded.
            (False, False) on failure or when vector service is unavailable.
        """
        if not self.vector_service or not self.vector_service.enabled:
            logger.warning("Vector service not available - skipping document indexing")
            return False, False

        try:
            if await self.vector_service.document_exists_in_namespace(document.id, namespace):
                logger.debug(
                    "Skipping index; document already in Pinecone",
                    extra={"document_id": document.id, "namespace": namespace},
                )
                return True, True

            # Prepare document data for vectorization
            document_data = {
                'id': document.id,
                'content': document.content,
                'source': document.source_type,
                'source_type': 'integration_document',
                'title': document.title,
                'url': document.source_url,
                'created_at': document.last_modified.isoformat(),
                'tags': document.tags + ['integration', document.document_type.value],
                'document_type': document.document_type.value,
                'security_relevance': document.security_relevance,
                'metadata': {
                    'integration_source': document.source_type,
                    'security_relevance': document.security_relevance,
                    'document_metadata': document.document_metadata.__dict__ if document.document_metadata else {}
                }
            }
            
            # Process with image processing enabled
            result = await self.vector_service.process_and_ingest_document(
                document_data,
                namespace=namespace,
                process_images=True,
                confluence_client=self.integrations.get('confluence') if 'confluence' in self.integrations else None,
                pinecone_index=self.vector_service.index
            )
            
            if result.get('success', False):
                logger.info(f"Successfully indexed document {document.id} with vectorization", {
                    'title': document.title,
                    'chunks_processed': result.get('chunks_processed', 0),
                    'images_processed': result.get('image_analysis', {}).get('images_processed', 0),
                    'security_relevant_images': result.get('image_analysis', {}).get('security_relevant_images', 0)
                })
                return True, False
            else:
                logger.error(f"Failed to index document {document.id}: {result.get('error', 'Unknown error')}")
                return False, False

        except Exception as e:
            logger.error(f"Error indexing document {document.id} with vectorization: {e}")
            return False, False
    
    async def batch_index_documents(self, documents: List[KnowledgeDocument], namespace: str = "integrations") -> Dict[str, Any]:
        """Batch index multiple documents with vectorization"""
        results = {
            'total': len(documents),
            'successful': 0,
            'skipped_existing': 0,
            'failed': 0,
            'images_processed': 0,
            'security_relevant_images': 0,
            'errors': []
        }
        
        logger.info(f"Starting batch indexing of {len(documents)} documents")
        
        for document in documents:
            try:
                success, skipped = await self.index_document_with_vectorization(document, namespace)
                if success:
                    results['successful'] += 1
                    if skipped:
                        results['skipped_existing'] += 1
                else:
                    results['failed'] += 1
                    results['errors'].append(f"Failed to index {document.title}")
            except Exception as e:
                results['failed'] += 1
                results['errors'].append(f"Error indexing {document.title}: {str(e)}")
        
        logger.info(f"Batch indexing completed: {results['successful']}/{results['total']} successful")
        return results
    
    async def _create_integration_from_state(self, state: IntegrationStateTable) -> Optional[IntegrationsIntegration]:
        """Create integration object from database state"""
        try:
            integration_type = state.integration_type.lower() if state.integration_type else ""
            if integration_type in ("confluenceintegration",):
                integration_type = "confluence"
            elif integration_type in ("notionintegration",):
                integration_type = "notion"
            
            if integration_type == "confluence":
                db = next(get_db())
                try:
                    from app.credentials_service import get_credentials_for_scoped_or_legacy_state

                    credentials = get_credentials_for_scoped_or_legacy_state(db, state.integration_name)
                    if credentials:
                        return ConfluenceIntegration(credentials.get("base_url", ""))
                finally:
                    db.close()
            elif integration_type == "notion":
                db = next(get_db())
                try:
                    from app.credentials_service import get_credentials_for_scoped_or_legacy_state

                    credentials = get_credentials_for_scoped_or_legacy_state(db, state.integration_name)
                    if credentials:
                        return NotionIntegration()
                finally:
                    db.close()
            elif integration_type in ["upload", "url"]:
                # Skip legacy/unsupported integration types gracefully
                logger.info(f"Skipping unsupported integration type: {integration_type} for {state.integration_name}")
                return None
            # Add other integration types as needed
            else:
                logger.info(f"Skipping unsupported integration type: {integration_type} for {state.integration_name}")
                return None
        except Exception as e:
            logger.error(f"Failed to create integration from state {state.integration_name}: {e}")
            return None
    
    async def _authenticate_integration(self, name: str, integration: IntegrationsIntegration) -> bool:
        """Authenticate integration using stored credentials"""
        try:
            db = next(get_db())
            try:
                from app.credentials_service import (
                    UserIntegrationCredentialsService,
                    get_credentials_for_scoped_or_legacy_state,
                )
                from app.database import IntegrationCredentialsTable, credential_manager
                from app.integration_scope import parse_scoped_integration_name

                credentials = get_credentials_for_scoped_or_legacy_state(db, name)
                if not credentials:
                    return False
                success = await integration.authenticate(credentials)

                parsed = parse_scoped_integration_name(name)
                if parsed:
                    uid, slug = parsed
                    UserIntegrationCredentialsService.update_connection_status(
                        db, uid, slug, "connected" if success else "failed"
                    )
                else:
                    cred = (
                        db.query(IntegrationCredentialsTable)
                        .filter(
                            IntegrationCredentialsTable.integration_name == name,
                            IntegrationCredentialsTable.is_active == True,
                        )
                        .first()
                    )
                    if cred:
                        cred.connection_status = "connected" if success else "failed"
                        cred.last_tested = datetime.utcnow()
                        db.commit()
                return success
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Failed to authenticate integration {name}: {e}")
            return False
    
    async def search_all(self, query: str, limit: int = 10, auto_index: bool = True) -> List[KnowledgeDocument]:
        """Search across all integrations with optional auto-indexing"""
        all_documents = []
        logger.info(f"Searching across {len(self.integrations)} integrations with query: '{query}'")
        
        # If no integrations are loaded, try to load them from database (but only once)
        if len(self.integrations) == 0 and not hasattr(self, '_loading_attempted'):
            logger.info("No integrations loaded, attempting to load from database")
            self._loading_attempted = True  # Prevent repeated loading attempts
            await self._load_integrations_from_database()
            logger.info(f"After loading, have {len(self.integrations)} integrations")
        
        for name, integration in self.integrations.items():
            try:
                logger.info(f"Searching integration: {name}")
                documents = await integration.search_documents(query, limit)
                logger.info(f"Found {len(documents)} documents from {name}")
                
                # Auto-index documents with vectorization if enabled
                if auto_index and self.vector_service and self.vector_service.enabled:
                    for doc in documents:
                        try:
                            await self.index_document_with_vectorization(doc, f"integrations_{name}")
                        except Exception as e:
                            logger.warning(f"Failed to auto-index document {doc.id}: {e}")
                
                all_documents.extend(documents)
            except Exception as e:
                logger.error(f"Error searching integration {name}: {e}")
        
        logger.info(f"Total documents found: {len(all_documents)}")
        
        # Sort by relevance and limit
        all_documents.sort(key=lambda x: x.security_relevance, reverse=True)
        return all_documents[:limit]
    
    async def _load_integrations_from_database(self):
        """Load active integrations from database"""
        try:
            from app.credentials_service import (
                IntegrationCredentialsService,
                UserIntegrationCredentialsService,
            )
            from app.database import get_db
            from app.integration_scope import parse_scoped_integration_name

            db = next(get_db())
            try:
                to_load: List[Tuple[str, str, Dict[str, Any]]] = []

                for uid in UserIntegrationCredentialsService.list_distinct_user_ids_with_integrations(db):
                    for info in UserIntegrationCredentialsService.list_active_integrations(db, uid):
                        slug = info["integration_name"]
                        creds = UserIntegrationCredentialsService.get_credentials(db, uid, slug)
                        if creds:
                            to_load.append(
                                (info["scoped_integration_name"], info["integration_type"].lower(), creds)
                            )

                legacy = IntegrationCredentialsService.list_active_integrations(db)
                for integration_info in legacy:
                    name = integration_info["integration_name"]
                    integration_type = integration_info["integration_type"].lower()
                    if integration_type == "openai":
                        continue
                    if integration_type not in ("confluence", "notion"):
                        continue
                    if parse_scoped_integration_name(name):
                        continue
                    creds = IntegrationCredentialsService.get_credentials(db, name)
                    if creds:
                        to_load.append((name, integration_type, creds))

                logger.info(f"Found {len(to_load)} knowledge integrations to load from database")

                for name, integration_type, credentials in to_load:
                    if name in self.integrations:
                        continue
                    try:
                        if integration_type == "confluence":
                            integration = ConfluenceIntegration(credentials.get("base_url", ""))
                        elif integration_type == "notion":
                            integration = NotionIntegration()
                        else:
                            continue

                        auth_success = await integration.authenticate(credentials)
                        if auth_success:
                            await self.add_integration(name, integration)
                            logger.info(f"Successfully loaded and authenticated integration: {name}")
                        else:
                            logger.warning(f"Failed to authenticate integration: {name}")
                    except Exception as e:
                        logger.error(f"Error loading integration {name}: {e}")
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error loading integrations from database: {e}")
    
    async def search_security_documents(self, limit: int = 10, auto_index: bool = True) -> List[KnowledgeDocument]:
        """Search for security-relevant documents with auto-indexing"""
        security_query = "security policy guideline authentication authorization encryption compliance"
        return await self.search_all(security_query, limit, auto_index)
    
    async def index_all_integration_documents(self, integration_name: Optional[str] = None) -> Dict[str, Any]:
        """Index all documents from integrations with full vectorization"""
        results = {
            'integrations_processed': 0,
            'total_documents_indexed': 0,
            'total_images_processed': 0,
            'total_security_relevant_images': 0,
            'errors': []
        }
        
        integrations_to_process = [integration_name] if integration_name else list(self.integrations.keys())
        
        logger.info(f"Starting comprehensive indexing of integrations: {integrations_to_process}")
        
        for name in integrations_to_process:
            if name not in self.integrations:
                results['errors'].append(f"Integration {name} not available")
                continue
            
            try:
                integration = self.integrations[name]
                logger.info(f"Indexing documents from integration: {name}")
                
                # Get all documents (use a broad search query)
                documents = await integration.search_documents(
                    "",
                    limit=int(os.getenv("INTEGRATION_INDEX_DOC_LIMIT", "500")),
                )
                
                if documents:
                    # Batch index with vectorization
                    batch_result = await self.batch_index_documents(documents, f"integrations_{name}")
                    
                    results['integrations_processed'] += 1
                    results['total_documents_indexed'] += batch_result['successful']
                    results['errors'].extend(batch_result['errors'])
                    
                    logger.info(f"Integration {name} indexing completed", {
                        'documents_found': len(documents),
                        'successfully_indexed': batch_result['successful'],
                        'skipped_existing': batch_result.get('skipped_existing', 0),
                        'failed': batch_result['failed']
                    })
                else:
                    logger.info(f"No documents found for integration {name}")
                    
            except Exception as e:
                error_msg = f"Error indexing integration {name}: {str(e)}"
                logger.error(error_msg)
                results['errors'].append(error_msg)
        
        logger.info("Comprehensive indexing completed", results)
        return results

