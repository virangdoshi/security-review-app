"""
Shared indexing service for both startup and periodic sync operations.
Consolidates all indexing logic to eliminate duplication.
Enhanced with comprehensive vectorization and image processing.
"""

import logging
from typing import Any, Dict

from app.credentials_service import IntegrationCredentialsService
from app.database import get_db
from app.services.vector_service import VectorService
from app.services.knowledge_integrations import IntegrationsManager
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

class IndexingService:
    """Shared service for knowledgebase indexing operations."""
    
    @staticmethod
    async def perform_indexing_operation(
        db: Session,
        operation_name: str = "indexing"
    ) -> Dict[str, Any]:
        """
        Perform the core indexing operation used by both startup and scheduler.
        Requires Pinecone vector database - no fallback allowed.
        Enhanced with comprehensive vectorization and image processing.
        
        Args:
            db: Database session
            operation_name: Name of the operation for logging (e.g., "startup indexing", "periodic sync")
            
        Returns:
            Dictionary containing comprehensive indexing statistics including vectorization metrics
            
        Raises:
            RuntimeError: If Pinecone vector service is not available
        """
        logger.info(f"🔄 Starting {operation_name} with comprehensive vectorization...")
        
        try:
            # Initialize vector service - REQUIRED
            vector_service = None
            vectorization_stats = {
                'enabled': False,
                'image_processing_available': False,
                'index_stats': {}
            }
            
            try:
                vector_service = VectorService()
                if not vector_service.enabled:
                    error_msg = "Pinecone vector service is required but not enabled"
                    logger.error(error_msg)
                    raise RuntimeError(error_msg)
                
                # Check vectorization capabilities
                vectorization_stats['enabled'] = True
                vectorization_stats['image_processing_available'] = getattr(vector_service, 'image_processor_available', False)
                
                # Get index statistics
                try:
                    vectorization_stats['index_stats'] = await vector_service.get_index_stats()
                except Exception as e:
                    logger.warning(f"Failed to get index stats: {e}")
                
                logger.info("✅ Vector service initialized and enabled", {
                    'image_processing_available': vectorization_stats['image_processing_available'],
                    'index_stats': vectorization_stats['index_stats']
                })
                
            except Exception as e:
                error_msg = f"Failed to initialize vector service: {e}"
                logger.error(error_msg)
                raise RuntimeError(error_msg)
            
            # Get all active integrations
            integrations = IntegrationCredentialsService.list_active_integrations(db)
            
            if not integrations:
                logger.info("   No active integrations found for indexing")
                return {
                    'total_indexed': 0,
                    'integration_count': 0,
                    'processed_integrations': [],
                    'errors': [],
                    'operation_name': operation_name
                }
            
            # Initialize integration manager
            manager = IntegrationsManager()
            await manager.async_init()
            total_indexed = 0
            total_images_processed = 0
            total_security_relevant_images = 0
            processed_integrations = []
            all_errors = []
            
            # Process each integration
            for integration in integrations:
                if integration['connection_status'] != 'connected':
                    logger.info(f"   ⏭️ Skipping {integration['integration_name']} - not connected")
                    continue
                
                logger.info(f"   📚 Starting indexing for {integration['integration_name']}...")
                
                # Get credentials and add integration
                credentials = IntegrationCredentialsService.get_credentials(db, integration['integration_name'])
                if credentials:
                    # Create integration based on type
                    integration_type = integration['integration_type']
                    integration_name = integration['integration_name']
                    
                    try:
                        # Add integration to manager
                        if integration_type == 'confluence':
                            from app.services.knowledge_integrations import ConfluenceIntegration
                            integration_obj = ConfluenceIntegration(credentials.get('base_url', ''))
                            await integration_obj.authenticate(credentials)
                            await manager.add_integration(integration_name, integration_obj)
                        elif integration_type == 'notion':
                            from app.services.knowledge_integrations import NotionIntegration
                            integration_obj = NotionIntegration()
                            await integration_obj.authenticate(credentials)
                            await manager.add_integration(integration_name, integration_obj)
                        elif integration_type == 'sharepoint':
                            from app.services.knowledge_integrations import SharePointIntegration
                            integration_obj = SharePointIntegration(credentials.get('site_url', ''))
                            await integration_obj.authenticate(credentials)
                            await manager.add_integration(integration_name, integration_obj)
                        else:
                            logger.warning(f"Unsupported integration type: {integration_type}")
                            continue
                        
                        # Search and index documents
                        documents = await integration_obj.search_documents("", limit=100)
                        indexed_count = 0
                        
                        for doc in documents:
                            try:
                                await manager.index_document_with_vectorization(doc, f"integrations_{integration_name}")
                                indexed_count += 1
                            except Exception as e:
                                logger.error(f"Failed to index document {doc.id}: {e}")
                                all_errors.append(f"{integration_name}: Failed to index {doc.id}")
                        
                        total_indexed += indexed_count
                        
                        # Track integration results
                        integration_result = {
                            'integration_name': integration_name,
                            'integration_type': integration_type,
                            'indexed_documents': indexed_count,
                            'new_documents': indexed_count,
                            'updated_documents': 0,
                            'deleted_documents': 0,
                            'processing_time': 0.0,
                            'errors': []
                        }
                        processed_integrations.append(integration_result)
                        
                        # Log results
                        logger.info(f"   ✅ Indexed {indexed_count} documents from {integration_name}")
                        
                    except Exception as e:
                        error_msg = f"Failed to process integration {integration_name}: {e}"
                        logger.error(f"   ❌ {error_msg}")
                        all_errors.append(error_msg)
                else:
                    error_msg = f"No credentials found for {integration['integration_name']}"
                    logger.warning(f"   ⚠️  {error_msg}")
                    all_errors.append(error_msg)
            
            # Log completion summary
            logger.info(f"📊 {operation_name.title()} completed: {total_indexed} total documents indexed")
            logger.info(f"🖼️  Vectorization summary: {total_images_processed} images processed, {total_security_relevant_images} security-relevant images")
            
            return {
                'total_indexed': total_indexed,
                'integration_count': len(processed_integrations),
                'processed_integrations': processed_integrations,
                'errors': all_errors,
                'operation_name': operation_name,
                'vector_service_available': True,  # Always true now since it's required
                'storage_type': 'pinecone_required',
                'vectorization_stats': {
                    'enabled': vectorization_stats.get('enabled', False),
                    'image_processing_available': vectorization_stats.get('image_processing_available', False),
                    'total_images_processed': total_images_processed,
                    'total_security_relevant_images': total_security_relevant_images,
                    'index_stats': vectorization_stats.get('index_stats', {})
                }
            }
            
        except Exception as e:
            logger.error(f"❌ {operation_name.title()} failed: {e}")
            raise
    
    @staticmethod
    async def perform_startup_indexing() -> Dict[str, Any]:
        """Perform startup indexing - wrapper around shared logic."""
        # Get database session
        db_gen = get_db()
        db = next(db_gen)
        
        try:
            return await IndexingService.perform_indexing_operation(
                db=db,
                operation_name="automatic document indexing"
            )
        finally:
            db.close()
    
    @staticmethod
    async def perform_periodic_sync() -> Dict[str, Any]:
        """Perform periodic sync - wrapper around shared logic."""
        # Get database session
        db_gen = get_db()
        db = next(db_gen)
        
        try:
            return await IndexingService.perform_indexing_operation(
                db=db,
                operation_name="periodic knowledgebase sync"
            )
        finally:
            db.close()
    
    @staticmethod
    def get_indexing_summary(stats: Dict[str, Any]) -> str:
        """Generate a human-readable summary of indexing results."""
        if stats['integration_count'] == 0:
            return "No integrations processed"
        
        summary_parts = [
            f"Processed {stats['integration_count']} integration(s)",
            f"Indexed {stats['total_indexed']} total documents"
        ]
        
        if stats['errors']:
            summary_parts.append(f"Encountered {len(stats['errors'])} errors")
        
        # Vector service is always required now
        summary_parts.append("Pinecone vector storage (required)")
        
        return " | ".join(summary_parts)
