"""
Document Index Service
Tracks which documents have been indexed and manages document indexing state
"""

import hashlib
from datetime import datetime
from typing import Any, Dict, List

from app.database import DocumentIndexTable, IntegrationStateTable, get_db
from app.logging_config import get_logger
from sqlalchemy.orm import Session

logger = get_logger(__name__)

class DocumentIndexService:
    """Manages document indexing state and tracking"""
    
    @staticmethod
    def generate_content_hash(content: str) -> str:
        """Generate a hash of document content for change detection"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    @staticmethod
    async def track_document_index(
        integration_name: str,
        source_document_id: str,
        title: str,
        content: str,
        vector_id: str,
        metadata: Dict[str, Any]
    ) -> bool:
        """Track a document that has been indexed"""
        try:
            db = next(get_db())
            try:
                content_hash = DocumentIndexService.generate_content_hash(content)
                
                # Check if document already exists
                existing = db.query(DocumentIndexTable).filter(
                    DocumentIndexTable.integration_name == integration_name,
                    DocumentIndexTable.source_document_id == source_document_id
                ).first()
                
                if existing:
                    # Update existing record
                    existing.title = title
                    existing.content_hash = content_hash
                    existing.last_updated = datetime.utcnow()
                    existing.vector_id = vector_id
                    existing.metadata = metadata
                    existing.is_active = True
                else:
                    # Create new record
                    doc_index = DocumentIndexTable(
                        id=f"{integration_name}_{source_document_id}",
                        integration_name=integration_name,
                        source_document_id=source_document_id,
                        title=title,
                        content_hash=content_hash,
                        indexed_at=datetime.utcnow(),
                        last_updated=datetime.utcnow(),
                        vector_id=vector_id,
                        document_metadata=metadata,
                        is_active=True
                    )
                    db.add(doc_index)
                
                db.commit()
                
                # Update integration document count
                DocumentIndexService._update_integration_document_count(integration_name, db)
                
                logger.info(f"Tracked document index: {integration_name}/{source_document_id}")
                return True
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to track document index: {e}")
            return False
    
    @staticmethod
    def _update_integration_document_count(integration_name: str, db: Session):
        """Update the document count for an integration"""
        try:
            count = db.query(DocumentIndexTable).filter(
                DocumentIndexTable.integration_name == integration_name,
                DocumentIndexTable.is_active == True
            ).count()
            
            integration_state = db.query(IntegrationStateTable).filter(
                IntegrationStateTable.integration_name == integration_name
            ).first()
            
            if integration_state:
                integration_state.document_count = count
                db.commit()
                
        except Exception as e:
            logger.error(f"Failed to update document count for {integration_name}: {e}")
    
    @staticmethod
    async def get_indexed_documents(integration_name: str) -> List[Dict[str, Any]]:
        """Get all indexed documents for an integration"""
        try:
            db = next(get_db())
            try:
                documents = db.query(DocumentIndexTable).filter(
                    DocumentIndexTable.integration_name == integration_name,
                    DocumentIndexTable.is_active == True
                ).all()
                
                return [
                    {
                        "id": doc.id,
                        "source_document_id": doc.source_document_id,
                        "title": doc.title,
                        "indexed_at": doc.indexed_at,
                        "last_updated": doc.last_updated,
                        "vector_id": doc.vector_id,
                        "metadata": doc.document_metadata
                    }
                    for doc in documents
                ]
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get indexed documents for {integration_name}: {e}")
            return []
    
    @staticmethod
    async def is_document_indexed(
        integration_name: str,
        source_document_id: str,
        content: str
    ) -> bool:
        """Check if a document is already indexed and if content has changed"""
        try:
            db = next(get_db())
            try:
                doc = db.query(DocumentIndexTable).filter(
                    DocumentIndexTable.integration_name == integration_name,
                    DocumentIndexTable.source_document_id == source_document_id,
                    DocumentIndexTable.is_active == True
                ).first()
                
                if not doc:
                    return False
                
                # Check if content has changed
                current_hash = DocumentIndexService.generate_content_hash(content)
                return doc.content_hash == current_hash
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to check if document is indexed: {e}")
            return False
    
    @staticmethod
    async def remove_document_index(integration_name: str, source_document_id: str) -> bool:
        """Remove a document from the index"""
        try:
            db = next(get_db())
            try:
                doc = db.query(DocumentIndexTable).filter(
                    DocumentIndexTable.integration_name == integration_name,
                    DocumentIndexTable.source_document_id == source_document_id
                ).first()
                
                if doc:
                    doc.is_active = False
                    db.commit()
                    
                    # Update integration document count
                    DocumentIndexService._update_integration_document_count(integration_name, db)
                    
                    logger.info(f"Removed document index: {integration_name}/{source_document_id}")
                    return True
                
                return False
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to remove document index: {e}")
            return False
    
    @staticmethod
    async def get_integration_stats(integration_name: str) -> Dict[str, Any]:
        """Get statistics for an integration"""
        try:
            db = next(get_db())
            try:
                # Get integration state
                state = db.query(IntegrationStateTable).filter(
                    IntegrationStateTable.integration_name == integration_name
                ).first()
                
                # Get document count by type
                documents = db.query(DocumentIndexTable).filter(
                    DocumentIndexTable.integration_name == integration_name,
                    DocumentIndexTable.is_active == True
                ).all()
                
                doc_types = {}
                for doc in documents:
                    doc_type = doc.document_metadata.get("document_type", "unknown")
                    doc_types[doc_type] = doc_types.get(doc_type, 0) + 1
                
                return {
                    "integration_name": integration_name,
                    "is_active": state.is_active if state else False,
                    "document_count": len(documents),
                    "last_sync": state.last_sync if state else None,
                    "sync_status": state.sync_status if state else "unknown",
                    "document_types": doc_types,
                    "last_connected": state.last_connected if state else None
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get integration stats for {integration_name}: {e}")
            return {}
