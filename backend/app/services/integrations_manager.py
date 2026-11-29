"""Persistence, search, and indexing orchestration for knowledge providers."""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from app.database import IntegrationStateTable, session_scope
from app.logging_config import get_logger
from app.services.vector_service import VectorService
from .integration_base import IntegrationsIntegration, KnowledgeDocument
from .confluence_integration import ConfluenceIntegration
from .notion_integration import NotionIntegration

logger = get_logger(__name__)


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
            with session_scope() as db:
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
        except Exception as e:
            logger.error(f"Failed to save integration state for {name}: {e}")
    
    async def _load_active_integrations_from_db(self):
        """Load active integrations from database and reconnect them"""
        try:
            with session_scope() as db:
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
                with session_scope() as db:
                    from app.credentials_service import get_credentials_for_scoped_or_legacy_state

                    credentials = get_credentials_for_scoped_or_legacy_state(db, state.integration_name)
                    if credentials:
                        return ConfluenceIntegration(credentials.get("base_url", ""))
            elif integration_type == "notion":
                with session_scope() as db:
                    from app.credentials_service import get_credentials_for_scoped_or_legacy_state

                    credentials = get_credentials_for_scoped_or_legacy_state(db, state.integration_name)
                    if credentials:
                        return NotionIntegration()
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
            with session_scope() as db:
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

            with session_scope() as db:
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

