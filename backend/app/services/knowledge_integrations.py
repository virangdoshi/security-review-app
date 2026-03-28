"""
Integrations Services
Integrates with various internal sources like Notion, Confluence, SharePoint
"""

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
from app.database import IntegrationStateTable, get_db
from app.logging_config import get_logger, log_performance
from app.services.document_classifier import (DocumentClassifier,
                                              DocumentMetadata, DocumentType)
from app.services.vector_service import VectorService

logger = get_logger(__name__)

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
    async def search_documents(self, query: str, limit: int = 50) -> List[KnowledgeDocument]:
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
            
            # Create authenticated session
            auth_string = f"{username}:{self.auth_token}"
            import base64
            encoded_auth = base64.b64encode(auth_string.encode()).decode()
            
            headers = {
                'Authorization': f'Basic {encoded_auth}',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
            
            session = aiohttp.ClientSession(headers=headers)
            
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
    
    async def search_documents(self, query: str, limit: int = 50) -> List[KnowledgeDocument]:
        """Search Confluence pages. Empty query lists recent pages (CQL type=page), not text ~ \"\"."""
        logger.info(f"Confluence search called with query: '{query}', limit: {limit}")
        
        if not self.session:
            logger.warning("Confluence search attempted without authentication session")
            return []
        
        try:
            search_url = f"{self.base_url}/wiki/rest/api/content/search"
            q = (query or "").strip()
            if q:
                safe = q.replace("\\", "\\\\").replace('"', '\\"')
                cql = f'text ~ "{safe}" and type=page'
            else:
                # Broad listing for startup / sync indexing (empty full-text matches poorly in CQL)
                cql = "type=page order by lastModified desc"
            
            documents: List[KnowledgeDocument] = []
            start = 0
            # With body.storage expanded, Confluence caps each response (often 50); page until `limit`.
            page_size = 50
            
            while len(documents) < limit:
                batch_limit = min(page_size, limit - len(documents))
                params = {
                    "cql": cql,
                    "limit": batch_limit,
                    "start": start,
                    "expand": "space,version,body.storage",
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
                                cql = "type=page"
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
            
            if not self.api_key:
                logger.error("Notion authentication failed: missing API key")
                return False
            
            # Create authenticated session
            headers = {
                'Authorization': f'Bearer {self.api_key}',
                'Notion-Version': '2022-06-28',
                'Content-Type': 'application/json'
            }
            
            session = aiohttp.ClientSession(headers=headers)
            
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
    
    @log_performance("notion_search")
    async def search_documents(self, query: str, limit: int = 50) -> List[KnowledgeDocument]:
        """Search Notion pages and databases"""
        if not self.session:
            logger.warning("Notion search attempted without authentication")
            return []
        
        logger.info("Starting Notion search", {
            'query': query,
            'limit': limit
        })
        
        try:
            search_url = 'https://api.notion.com/v1/search'
            payload = {
                'query': query,
                'page_size': min(limit, 100),
                'sort': {
                    'direction': 'descending',
                    'timestamp': 'last_edited_time'
                }
            }
            
            logger.debug(f"Making Notion search request", {
                'url': search_url,
                'payload': payload
            })
            
            async with self.session.post(search_url, json=payload) as response:
                if response.status != 200:
                    logger.error(f"Notion search failed", {
                        'status': response.status,
                        'error': await response.text()
                    })
                    return []
                
                data = await response.json()
                documents = []
                
                logger.debug(f"Notion search results received", {
                    'total_results': data.get('total', 0),
                    'results_count': len(data.get('results', []))
                })
                
                for result in data.get('results', []):
                    properties = result.get('properties', {})
                    title = self._extract_title(properties)
                    content = self._extract_content(result['id'])
                    
                    # Classify document and extract metadata
                    document_type = self.classifier.classify_document(title, content, title)
                    document_metadata = self.classifier.extract_metadata(title, content, document_type)
                    
                    # Calculate security relevance
                    security_relevance = self.classifier.get_document_priority(document_type)
                    if self.classifier.is_security_relevant(document_type, document_metadata):
                        security_relevance = min(security_relevance + 3, 10)
                    
                    doc = KnowledgeDocument(
                        id=result['id'],
                        title=title,
                        content=content,
                        source_type='notion',
                        source_url=result.get('url', ''),
                        last_modified=datetime.fromisoformat(
                            result.get('last_edited_time', datetime.utcnow().isoformat())
                        ),
                        metadata={
                            'created_time': result.get('created_time', ''),
                            'parent_id': result.get('parent', {}).get('page_id', ''),
                            'properties': properties,
                            'document_type': document_type.value,
                            'document_metadata': document_metadata.__dict__
                        },
                        tags=self._extract_tags_from_properties(properties) + [document_type.value],
                        document_type=document_type,
                        document_metadata=document_metadata,
                        security_relevance=security_relevance
                    )
                    documents.append(doc)
                    logger.debug(f"Notion document processed", {
                        'title': title,
                        'document_type': document_type.value,
                        'security_relevance': security_relevance
                    })
                
                logger.info(f"Notion search completed", {
                    'documents_found': len(documents),
                    'search_query': query
                })
                
                return documents
                
        except Exception as e:
            logger.error(f"Notion search failed", {
                'error': str(e),
                'error_type': type(e).__name__,
                'query': query
            })
            return []
    
    async def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Get specific Notion page"""
        if not self.session:
            return None
        
        try:
            url = f'https://api.notion.com/v1/pages/{document_id}'
            async with self.session.get(url) as response:
                if response.status != 200:
                    return None
                
                data = await response.json()
                properties = data.get('properties', {})
                title = self._extract_title(properties)
                content = self._extract_content(data['id'])
                
                return KnowledgeDocument(
                    id=data['id'],
                    title=title,
                    content=content,
                    source_type='notion',
                    source_url=data.get('url', ''),
                    last_modified=datetime.fromisoformat(
                        data.get('last_edited_time', datetime.utcnow().isoformat())
                    ),
                    metadata={
                        'created_time': data.get('created_time', ''),
                        'parent_id': data.get('parent', {}).get('page_id', ''),
                        'properties': properties
                    },
                    tags=self._extract_tags_from_properties(properties)
                )
                
        except Exception as e:
            print(f"Failed to get Notion document: {e}")
            return None
    
    async def list_spaces(self) -> List[Dict[str, Any]]:
        """List Notion workspaces"""
        if not self.session:
            return []
        
        try:
            async with self.session.get('https://api.notion.com/v1/search') as response:
                if response.status != 200:
                    return []
                
                data = await response.json()
                # Notion doesn't have traditional spaces, return workspace info
                return [{
                    'id': 'default',
                    'name': 'Notion Workspace',
                    'type': 'notion',
                    'description': 'Primary Notion workspace'
                }]
                
        except Exception as e:
            print(f"Failed to list Notion spaces: {e}")
            return []
    
    def _extract_title(self, properties: Dict) -> str:
        """Extract title from Notion properties"""
        title_prop = properties.get('Name') or properties.get('Title') or properties.get('title')
        if title_prop and title_prop.get('title'):
            return title_prop['title'][0]['text']['content'] if title_prop['title'] else 'Untitled'
        return 'Untitled'
    
    def _extract_content(self, page_id: str) -> str:
        """Extract content from Notion page (simplified)"""
        # In a real implementation, you'd fetch blocks
        return f"Notion page content for {page_id}"
    
    def _extract_tags_from_properties(self, properties: Dict) -> List[str]:
        """Extract tags from Notion properties"""
        tags = []
        
        # Look for select or multi-select properties
        for prop_name, prop_data in properties.items():
            if prop_data.get('type') == 'multi_select':
                tags.extend([tag['name'] for tag in prop_data.get('multi_select', [])])
            elif prop_data.get('type') == 'select' and prop_data.get('select'):
                tags.append(prop_data['select']['name'])
        
        return tags

class SharePointIntegration(IntegrationsIntegration):
    """Integration with Microsoft SharePoint"""
    
    def __init__(self, site_url: str):
        self.site_url = site_url.rstrip('/')
        self.session = None
        self.access_token = None
        self.classifier = DocumentClassifier()
        
        logger.info("SharePointIntegration initialized", {
            'site_url': site_url,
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
        """Authenticate with SharePoint using OAuth"""
        logger.info("Starting SharePoint authentication", {
            'site_url': self.site_url,
            'tenant_id': credentials.get('tenant_id'),
            'client_id': credentials.get('client_id')
        })
        
        temp_session = None
        try:
            client_id = credentials.get('client_id')
            client_secret = credentials.get('client_secret')
            tenant_id = credentials.get('tenant_id')
            
            if not all([client_id, client_secret, tenant_id]):
                logger.error("SharePoint authentication failed: missing credentials")
                return False
            
            # Get access token
            token_url = f'https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token'
            token_data = {
                'client_id': client_id,
                'client_secret': client_secret,
                'scope': f'https://{self.site_url.split("//")[1]}/.default',
                'grant_type': 'client_credentials'
            }
            
            logger.debug("Requesting SharePoint access token")
            temp_session = aiohttp.ClientSession()
            async with temp_session.post(token_url, data=token_data) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"SharePoint token request failed", {
                        'status': response.status,
                        'error': error_text,
                        'tenant_id': tenant_id,
                        'client_id': client_id,
                        'site_url': self.site_url
                    })
                    return False
                
                token_data = await response.json()
                self.access_token = token_data.get('access_token')
                
                if not self.access_token:
                    logger.error("SharePoint authentication failed: no access token received")
                    return False
            
            # Create authenticated session
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Accept': 'application/json',
                'Content-Type': 'application/json'
            }
            
            self.session = aiohttp.ClientSession(headers=headers)
            
            # Test authentication
            logger.debug("Testing SharePoint API connection")
            test_url = f"https://graph.microsoft.com/v1.0/sites/{self.site_url.split('//')[1]}"
            async with self.session.get(test_url) as response:
                success = response.status == 200
                if success:
                    site_data = await response.json()
                    logger.info(f"SharePoint authentication successful", {
                        'site_name': site_data.get('displayName', 'Unknown'),
                        'site_id': site_data.get('id', 'Unknown')
                    })
                else:
                    logger.error(f"SharePoint authentication failed", {
                        'status': response.status,
                        'error': await response.text()
                    })
                    # Clean up session on failure
                    await self.session.close()
                    self.session = None
                return success
                
        except Exception as e:
            logger.error(f"SharePoint authentication failed", {
                'error': str(e),
                'error_type': type(e).__name__
            })
            # Clean up session on exception
            if self.session:
                await self.session.close()
                self.session = None
            return False
        finally:
            # Always clean up temp session
            if temp_session:
                await temp_session.close()
                temp_session = None
    
    @log_performance("sharepoint_search")
    async def search_documents(self, query: str, limit: int = 50) -> List[KnowledgeDocument]:
        """Search SharePoint documents using Microsoft Graph API"""
        if not self.session:
            logger.warning("SharePoint search attempted without authentication")
            return []
        
        logger.info("Starting SharePoint search", {
            'query': query,
            'limit': limit,
            'site_url': self.site_url
        })
        
        try:
            search_url = 'https://graph.microsoft.com/v1.0/search/query'
            payload = {
                'requests': [
                    {
                        'entityTypes': ['driveItem'],
                        'query': {
                            'queryString': f'"{query}"'
                        },
                        'from': 0,
                        'size': limit
                    }
                ]
            }
            
            logger.debug(f"Making SharePoint search request", {
                'url': search_url,
                'payload': payload
            })
            
            async with self.session.post(search_url, json=payload) as response:
                if response.status != 200:
                    logger.error(f"SharePoint search failed", {
                        'status': response.status,
                        'error': await response.text()
                    })
                    return []
                
                data = await response.json()
                documents = []
                
                logger.debug(f"SharePoint search results received", {
                    'total_results': len(data.get('value', []))
                })
                
                for result in data.get('value', [])[0].get('hitsContainers', [])[0].get('hits', []):
                    resource = result.get('resource', {})
                    title = resource.get('name', '')
                    description = resource.get('description', '')
                    
                    # Classify document and extract metadata
                    document_type = self.classifier.classify_document(title, description, title)
                    document_metadata = self.classifier.extract_metadata(title, description, document_type)
                    
                    # Calculate security relevance
                    security_relevance = self.classifier.get_document_priority(document_type)
                    if self.classifier.is_security_relevant(document_type, document_metadata):
                        security_relevance = min(security_relevance + 3, 10)
                    
                    doc = KnowledgeDocument(
                        id=resource.get('id', ''),
                        title=title,
                        content=description,
                        source_type='sharepoint',
                        source_url=resource.get('webUrl', ''),
                        last_modified=datetime.fromisoformat(
                            resource.get('lastModifiedDateTime', datetime.utcnow().isoformat())
                        ),
                        metadata={
                            'file_type': resource.get('file', {}).get('mimeType', ''),
                            'size': resource.get('size', 0),
                            'created_by': resource.get('createdBy', {}).get('user', {}).get('displayName', ''),
                            'parent_path': resource.get('parentReference', {}).get('path', ''),
                            'document_type': document_type.value,
                            'document_metadata': document_metadata.__dict__
                        },
                        tags=self._extract_tags_from_filename(resource.get('name', '')) + [document_type.value],
                        document_type=document_type,
                        document_metadata=document_metadata,
                        security_relevance=security_relevance
                    )
                    documents.append(doc)
                    logger.debug(f"SharePoint document processed", {
                        'title': title,
                        'document_type': document_type.value,
                        'security_relevance': security_relevance
                    })
                
                logger.info(f"SharePoint search completed", {
                    'documents_found': len(documents),
                    'search_query': query,
                    'site_url': self.site_url
                })
                
                return documents
                
        except Exception as e:
            logger.error(f"SharePoint search failed", {
                'error': str(e),
                'error_type': type(e).__name__,
                'query': query
            })
            return []
    
    async def get_document(self, document_id: str) -> Optional[KnowledgeDocument]:
        """Get specific SharePoint document"""
        if not self.session:
            return None
        
        try:
            url = f'https://graph.microsoft.com/v1.0/drive/items/{document_id}'
            async with self.session.get(url) as response:
                if response.status != 200:
                    return None
                
                resource = await response.json()
                
                return KnowledgeDocument(
                    id=resource.get('id', ''),
                    title=resource.get('name', ''),
                    content=resource.get('description', ''),
                    source_type='sharepoint',
                    source_url=resource.get('webUrl', ''),
                    last_modified=datetime.fromisoformat(
                        resource.get('lastModifiedDateTime', datetime.utcnow().isoformat())
                    ),
                    metadata={
                        'file_type': resource.get('file', {}).get('mimeType', ''),
                        'size': resource.get('size', 0),
                        'created_by': resource.get('createdBy', {}).get('user', {}).get('displayName', ''),
                        'parent_path': resource.get('parentReference', {}).get('path', '')
                    },
                    tags=self._extract_tags_from_filename(resource.get('name', ''))
                )
                
        except Exception as e:
            print(f"Failed to get SharePoint document: {e}")
            return None
    
    async def list_spaces(self) -> List[Dict[str, Any]]:
        """List SharePoint sites"""
        if not self.session:
            return []
        
        try:
            url = 'https://graph.microsoft.com/v1.0/sites'
            async with self.session.get(url) as response:
                if response.status != 200:
                    return []
                
                data = await response.json()
                spaces = []
                
                for site in data.get('value', []):
                    spaces.append({
                        'id': site.get('id', ''),
                        'name': site.get('displayName', ''),
                        'type': 'sharepoint',
                        'description': site.get('description', '')
                    })
                
                return spaces
                
        except Exception as e:
            print(f"Failed to list SharePoint sites: {e}")
            return []
    
    def _extract_tags_from_filename(self, filename: str) -> List[str]:
        """Extract security-related tags from filename"""
        security_keywords = [
            'security', 'policy', 'guideline', 'standard', 'procedure',
            'authentication', 'authorization', 'encryption', 'compliance'
        ]
        
        filename_lower = filename.lower()
        tags = []
        
        for keyword in security_keywords:
            if keyword in filename_lower:
                tags.append(keyword)
        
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
                # Update or create integration state
                existing = db.query(IntegrationStateTable).filter(
                    IntegrationStateTable.integration_name == name
                ).first()
                
                if existing:
                    existing.is_active = True
                    existing.last_connected = datetime.utcnow()
                    existing.integration_type = integration.__class__.__name__
                else:
                    state = IntegrationStateTable(
                        integration_name=name,
                        integration_type=integration.__class__.__name__,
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
            
            if integration_type == "confluence":
                # Get credentials from database
                db = next(get_db())
                try:
                    from app.database import (IntegrationCredentialsTable,
                                              credential_manager)
                    cred = db.query(IntegrationCredentialsTable).filter(
                        IntegrationCredentialsTable.integration_name == state.integration_name
                    ).first()
                    
                    if cred and cred.is_active:
                        credentials = credential_manager.decrypt_credentials(cred.encrypted_credentials)
                        integration = ConfluenceIntegration(credentials.get("base_url", ""))
                        return integration
                finally:
                    db.close()
            elif integration_type == "notion":
                # Get credentials from database
                db = next(get_db())
                try:
                    from app.database import (IntegrationCredentialsTable,
                                              credential_manager)
                    cred = db.query(IntegrationCredentialsTable).filter(
                        IntegrationCredentialsTable.integration_name == state.integration_name
                    ).first()
                    
                    if cred and cred.is_active:
                        credentials = credential_manager.decrypt_credentials(cred.encrypted_credentials)
                        integration = NotionIntegration()
                        return integration
                finally:
                    db.close()
            elif integration_type == "sharepoint":
                # Get credentials from database
                db = next(get_db())
                try:
                    from app.database import (IntegrationCredentialsTable,
                                              credential_manager)
                    cred = db.query(IntegrationCredentialsTable).filter(
                        IntegrationCredentialsTable.integration_name == state.integration_name
                    ).first()
                    
                    if cred and cred.is_active:
                        credentials = credential_manager.decrypt_credentials(cred.encrypted_credentials)
                        integration = SharePointIntegration(credentials.get("site_url", ""))
                        return integration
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
                from app.database import (IntegrationCredentialsTable,
                                          credential_manager)
                cred = db.query(IntegrationCredentialsTable).filter(
                    IntegrationCredentialsTable.integration_name == name
                ).first()
                
                if cred and cred.is_active:
                    credentials = credential_manager.decrypt_credentials(cred.encrypted_credentials)
                    success = await integration.authenticate(credentials)
                    
                    # Update connection status
                    cred.connection_status = "connected" if success else "failed"
                    cred.last_tested = datetime.utcnow()
                    db.commit()
                    
                    return success
                return False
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
            from app.credentials_service import IntegrationCredentialsService
            from app.database import get_db
            
            db = next(get_db())
            try:
                # Get all active integrations
                active_integrations = IntegrationCredentialsService.list_active_integrations(db)
                logger.info(f"Found {len(active_integrations)} active integrations in database")
                
                for integration_info in active_integrations:
                    name = integration_info['integration_name']
                    integration_type = integration_info['integration_type']
                    
                    # Skip if already loaded
                    if name in self.integrations:
                        continue
                    
                    # Skip non-knowledge integrations like OpenAI
                    if integration_type == 'openai':
                        logger.debug(f"Skipping LLM integration: {name}")
                        continue
                    
                    try:
                        # Get credentials (returns decrypted credentials directly)
                        credentials = IntegrationCredentialsService.get_credentials(db, name)
                        if not credentials:
                            logger.warning(f"No credentials found for integration: {name}")
                            continue
                        
                        # Create integration based on type
                        if integration_type == 'confluence':
                            integration = ConfluenceIntegration(credentials.get('base_url', ''))
                        elif integration_type == 'notion':
                            integration = NotionIntegration()
                        elif integration_type == 'sharepoint':
                            integration = SharePointIntegration(credentials.get('site_url', ''))
                        else:
                            logger.info(f"Skipping unsupported integration type: {integration_type} for {name}")
                            continue
                        
                        # Authenticate and add to manager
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

