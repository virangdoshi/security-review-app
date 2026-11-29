"""Confluence knowledge-source integration."""

import base64
import os
import re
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
            encoded_auth = base64.b64encode(auth_string.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {encoded_auth}',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
            
            session = aiohttp.ClientSession(
                headers=headers, timeout=provider_http_timeout()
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

