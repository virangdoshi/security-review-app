"""
Shared indexing service for both startup and periodic sync operations.
Consolidates all indexing logic to eliminate duplication.
Enhanced with comprehensive vectorization and image processing.
"""

import logging
import os
from typing import Any, Dict, List

from app.credentials_service import IntegrationCredentialsService, UserIntegrationCredentialsService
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
            
            # Build work list: per-user knowledge integrations + legacy global rows
            from app.integration_scope import parse_scoped_integration_name

            integrations: List[Dict[str, Any]] = []
            for uid in UserIntegrationCredentialsService.list_distinct_user_ids_with_integrations(db):
                for row in UserIntegrationCredentialsService.list_active_integrations(db, uid):
                    integrations.append(
                        {
                            "integration_name": row["scoped_integration_name"],
                            "integration_type": row["integration_type"],
                            "connection_status": row.get("connection_status") or "unknown",
                            "_user_id": uid,
                            "_slug": row["integration_name"],
                        }
                    )
            legacy = IntegrationCredentialsService.list_active_integrations(db)
            for row in legacy:
                name = row["integration_name"]
                it = (row.get("integration_type") or "").lower()
                if it == "openai" or it not in ("confluence", "notion", "sharepoint"):
                    continue
                if parse_scoped_integration_name(name):
                    continue
                integrations.append(
                    {
                        "integration_name": name,
                        "integration_type": row["integration_type"],
                        "connection_status": row.get("connection_status") or "unknown",
                    }
                )

            if not integrations:
                logger.info("   No active integrations found for indexing")
                return {
                    'total_indexed': 0,
                    'total_skipped_existing': 0,
                    'integration_count': 0,
                    'processed_integrations': [],
                    'errors': [],
                    'operation_name': operation_name
                }
            
            # Initialize integration manager + catalog sync (UI lists SQL `documents` table)
            from app.services.document_service import DocumentService

            catalog = DocumentService(db)
            manager = IntegrationsManager()
            await manager.async_init()
            index_limit = int(os.getenv("INTEGRATION_INDEX_DOC_LIMIT", "500"))
            total_indexed = 0
            total_skipped_existing = 0
            total_images_processed = 0
            total_security_relevant_images = 0
            processed_integrations = []
            all_errors = []
            
            # Process each integration
            for integration in integrations:
                if integration.get("connection_status") == "failed":
                    logger.info(f"   ⏭️ Skipping {integration['integration_name']} - connection failed")
                    continue
                
                logger.info(f"   📚 Starting indexing for {integration['integration_name']}...")
                
                # Get credentials and add integration
                if "_user_id" in integration and "_slug" in integration:
                    credentials = UserIntegrationCredentialsService.get_credentials(
                        db, integration["_user_id"], integration["_slug"]
                    )
                else:
                    credentials = IntegrationCredentialsService.get_credentials(
                        db, integration["integration_name"]
                    )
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
                        ns = f"integrations_{integration_name}"
                        documents = await integration_obj.search_documents("", limit=index_limit)
                        indexed_count = 0
                        skipped_count = 0
                        
                        for doc in documents:
                            try:
                                ok, skipped = await manager.index_document_with_vectorization(
                                    doc, ns
                                )
                                if ok:
                                    catalog.ensure_integration_catalog_row(
                                        doc_id=str(doc.id),
                                        title=doc.title,
                                        source_url=doc.source_url or "",
                                        document_type_label=getattr(
                                            doc.document_type, "value", str(doc.document_type)
                                        ),
                                        content_for_size=doc.content or "",
                                        pinecone_namespace=ns,
                                    )
                                    if skipped:
                                        skipped_count += 1
                                    else:
                                        indexed_count += 1
                                else:
                                    all_errors.append(f"{integration_name}: Failed to index {doc.id}")
                            except Exception as e:
                                logger.error(f"Failed to index document {doc.id}: {e}")
                                all_errors.append(f"{integration_name}: Failed to index {doc.id}")
                        
                        total_indexed += indexed_count
                        total_skipped_existing += skipped_count
                        
                        # Track integration results
                        integration_result = {
                            'integration_name': integration_name,
                            'integration_type': integration_type,
                            'indexed_documents': indexed_count,
                            'skipped_existing': skipped_count,
                            'new_documents': indexed_count,
                            'updated_documents': 0,
                            'deleted_documents': 0,
                            'processing_time': 0.0,
                            'errors': []
                        }
                        processed_integrations.append(integration_result)
                        
                        # Log results
                        logger.info(
                            f"   ✅ {integration_name}: {indexed_count} newly indexed, "
                            f"{skipped_count} skipped (already in Pinecone)"
                        )
                        
                    except Exception as e:
                        error_msg = f"Failed to process integration {integration_name}: {e}"
                        logger.error(f"   ❌ {error_msg}")
                        all_errors.append(error_msg)
                else:
                    error_msg = f"No credentials found for {integration['integration_name']}"
                    logger.warning(f"   ⚠️  {error_msg}")
                    all_errors.append(error_msg)
            
            # Log completion summary
            logger.info(
                f"📊 {operation_name.title()} completed: {total_indexed} newly indexed, "
                f"{total_skipped_existing} skipped (already indexed)"
            )
            logger.info(f"🖼️  Vectorization summary: {total_images_processed} images processed, {total_security_relevant_images} security-relevant images")
            
            return {
                'total_indexed': total_indexed,
                'total_skipped_existing': total_skipped_existing,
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
    async def _reindex_sql_uploads_missing_from_pinecone(db: Session) -> Dict[str, Any]:
        """
        Re-ingest uploads that exist in SQL and on disk but are absent from Pinecone
        (e.g. index cleared, failed prior ingest, or DB restored without vectors).
        """
        from app.database import DocumentTable
        from app.services.document_service import DocumentService

        upload_dir = os.path.abspath(os.getenv("UPLOAD_DIR", "./uploads"))
        rows = db.query(DocumentTable).filter(DocumentTable.file_path.isnot(None)).all()
        if not rows:
            return {"reindexed": 0, "skipped": False, "errors": []}

        try:
            ds = DocumentService(db)
        except RuntimeError as e:
            logger.warning("Skipping SQL upload reindex: %s", e)
            return {"reindexed": 0, "skipped": True, "errors": [str(e)]}

        reindexed = 0
        errors: List[str] = []

        for row in rows:
            path = (row.file_path or "").strip()
            if not path:
                continue
            if not os.path.isfile(path):
                alt = os.path.join(upload_dir, os.path.basename(path))
                if os.path.isfile(alt):
                    path = alt
                else:
                    logger.debug("Upload file not on disk, skip reindex: %s", row.file_path)
                    continue

            try:
                existing = await ds.get_document(row.id)
                if existing:
                    continue
            except Exception as e:
                errors.append(f"{row.id}: check failed: {e}")
                continue

            try:
                await ds.create_document(
                    id=row.id,
                    filename=row.filename,
                    document_type=row.document_type,
                    file_size_bytes=row.size_bytes or 0,
                    content=None,
                    file_path=path,
                    source_url=row.source_url,
                )
                reindexed += 1
                logger.info("Reindexed missing upload into Pinecone: %s", row.id)
            except Exception as e:
                err = f"{row.id}: {e}"
                errors.append(err)
                logger.error("Failed to reindex upload %s: %s", row.id, e)

        if reindexed or errors:
            logger.info(
                "SQL upload reindex: %s document(s) reindexed to Pinecone, %s error(s)",
                reindexed,
                len(errors),
            )
        return {"reindexed": reindexed, "skipped": False, "errors": errors}
    
    @staticmethod
    async def perform_startup_indexing() -> Dict[str, Any]:
        """Perform startup indexing - integrations + any SQL uploads missing from Pinecone."""
        # Get database session
        db_gen = get_db()
        db = next(db_gen)
        
        try:
            stats = await IndexingService.perform_indexing_operation(
                db=db,
                operation_name="automatic document indexing"
            )
            upload_stats = await IndexingService._reindex_sql_uploads_missing_from_pinecone(db)
            stats["upload_reindex"] = upload_stats
            return stats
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
        ur = stats.get("upload_reindex") or {}
        reindexed_uploads = int(ur.get("reindexed") or 0)

        if stats["integration_count"] == 0:
            base = "No integrations processed"
            if reindexed_uploads:
                base += f" | Reindexed {reindexed_uploads} upload(s) into Pinecone"
            return base

        skipped = int(stats.get("total_skipped_existing") or 0)
        summary_parts = [
            f"Processed {stats['integration_count']} integration(s)",
            f"Indexed {stats['total_indexed']} new document(s)",
        ]
        if skipped:
            summary_parts.append(f"Skipped {skipped} already in Pinecone")
        if reindexed_uploads:
            summary_parts.append(f"Reindexed {reindexed_uploads} upload(s) into Pinecone")

        if stats["errors"]:
            summary_parts.append(f"Encountered {len(stats['errors'])} errors")

        summary_parts.append("Pinecone vector storage (required)")

        return " | ".join(summary_parts)
