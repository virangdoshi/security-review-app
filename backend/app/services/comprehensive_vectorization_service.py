"""
Comprehensive Vectorization Service
Coordinates vectorization across all document indexing and security reviews
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.logging_config import get_logger
from app.services.analysis_service import AnalysisService
from app.services.document_service import DocumentService
from app.services.knowledge_integrations import IntegrationsManager
from app.services.vector_service import VectorService
from sqlalchemy.orm import Session

logger = get_logger(__name__)

@dataclass
class VectorizationResults:
    """Results from vectorization operations"""
    documents_processed: int
    images_processed: int
    security_relevant_images: int
    security_reviews_completed: int
    security_findings_generated: int
    errors: List[str]
    start_time: datetime
    end_time: Optional[datetime] = None
    
    @property
    def duration_seconds(self) -> float:
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0

class ComprehensiveVectorizationService:
    """
    Comprehensive service that coordinates vectorization across:
    - Document indexing (uploads, integrations)
    - Security reviews with image processing
    - Knowledge base management
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.vector_service = None
        self.document_service = None
        self.integrations_manager = None
        self.analysis_service = None
        self._initialized = False
    
    async def initialize(self):
        """Initialize all services"""
        if self._initialized:
            return
        
        try:
            logger.info("Initializing comprehensive vectorization service")
            
            # Initialize vector service
            self.vector_service = VectorService()
            if not self.vector_service.enabled:
                logger.warning("Vector service not enabled - some features will be limited")
            
            # Initialize document service
            self.document_service = DocumentService(self.db)
            
            # Initialize integrations manager
            self.integrations_manager = IntegrationsManager()
            await self.integrations_manager.async_init()
            
            # Initialize analysis service
            self.analysis_service = AnalysisService(self.db)
            
            self._initialized = True
            logger.info("Comprehensive vectorization service initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize vectorization service: {e}")
            raise
    
    async def index_uploaded_document(
        self, 
        document_id: str, 
        filename: str, 
        document_type: str, 
        file_size_bytes: int,
        content: Optional[str] = None,
        file_path: Optional[str] = None,
        source_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """Index an uploaded document with full vectorization"""
        if not self._initialized:
            await self.initialize()
        
        try:
            logger.info(f"Indexing uploaded document: {filename}")
            
            # Create document using document service (includes image processing)
            document = await self.document_service.create_document(
                id=document_id,
                filename=filename,
                document_type=document_type,
                file_size_bytes=file_size_bytes,
                content=content,
                file_path=file_path,
                source_url=source_url
            )
            
            return {
                'success': True,
                'document_id': document.id,
                'filename': document.filename,
                'document_type': document.document_type,
                'message': 'Document indexed successfully with vectorization'
            }
            
        except Exception as e:
            logger.error(f"Failed to index uploaded document {filename}: {e}")
            return {
                'success': False,
                'error': str(e),
                'message': 'Failed to index document'
            }
    
    async def index_integration_documents(
        self, 
        integration_names: Optional[List[str]] = None,
        max_documents_per_integration: int = 100
    ) -> VectorizationResults:
        """Index documents from integrations with full vectorization"""
        if not self._initialized:
            await self.initialize()
        
        start_time = datetime.utcnow()
        results = VectorizationResults(
            documents_processed=0,
            images_processed=0,
            security_relevant_images=0,
            security_reviews_completed=0,
            security_findings_generated=0,
            errors=[],
            start_time=start_time
        )
        
        try:
            logger.info(f"Starting integration document indexing")
            
            # Get integration documents
            integrations_to_process = integration_names or list(self.integrations_manager.integrations.keys())
            
            for integration_name in integrations_to_process:
                try:
                    integration = self.integrations_manager.integrations.get(integration_name)
                    if not integration:
                        results.errors.append(f"Integration {integration_name} not found")
                        continue
                    
                    logger.info(f"Processing integration: {integration_name}")
                    
                    # Search for documents
                    documents = await integration.search_documents("", limit=max_documents_per_integration)
                    
                    if documents:
                        # Index documents with vectorization
                        batch_result = await self.integrations_manager.batch_index_documents(
                            documents, 
                            f"integrations_{integration_name}"
                        )
                        
                        results.documents_processed += batch_result['successful']
                        results.errors.extend(batch_result['errors'])
                        
                        logger.info(f"Integration {integration_name} completed", {
                            'documents_found': len(documents),
                            'successfully_indexed': batch_result['successful']
                        })
                    
                except Exception as e:
                    error_msg = f"Error processing integration {integration_name}: {str(e)}"
                    logger.error(error_msg)
                    results.errors.append(error_msg)
            
            results.end_time = datetime.utcnow()
            
            logger.info("Integration document indexing completed", {
                'duration_seconds': results.duration_seconds,
                'documents_processed': results.documents_processed,
                'errors_count': len(results.errors)
            })
            
        except Exception as e:
            logger.error(f"Failed to index integration documents: {e}")
            results.errors.append(str(e))
            results.end_time = datetime.utcnow()
        
        return results
    
    async def perform_security_review_with_vectorization(
        self,
        document_id: str,
        analysis_type: str = "comprehensive",
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Perform security review with full vectorization and image processing"""
        if not self._initialized:
            await self.initialize()
        
        try:
            logger.info(f"Starting security review with vectorization for document: {document_id}")
            
            # Perform security analysis (includes image processing)
            analysis_response = await self.analysis_service.perform_analysis(
                analysis_id=f"review_{document_id}_{int(datetime.utcnow().timestamp())}",
                document_id=document_id,
                analysis_type=analysis_type,
                options=options or {}
            )
            
            # Extract image analysis results
            image_analysis = analysis_response.analysis_metadata.get('image_analysis', {})
            
            return {
                'success': True,
                'analysis_id': analysis_response.analysis_id,
                'document_id': analysis_response.document_id,
                'findings_count': len(analysis_response.findings),
                'confidence_score': analysis_response.confidence_score,
                'image_analysis': image_analysis,
                'components_count': len(analysis_response.components),
                'threats_count': len(analysis_response.threats),
                'message': 'Security review completed with vectorization'
            }
            
        except Exception as e:
            logger.error(f"Failed to perform security review with vectorization: {e}")
            return {
                'success': False,
                'error': str(e),
                'message': 'Failed to perform security review'
            }
    
    async def perform_comprehensive_vectorization(
        self,
        index_integrations: bool = True,
        integration_names: Optional[List[str]] = None,
        perform_security_reviews: bool = True,
        security_review_document_ids: Optional[List[str]] = None
    ) -> VectorizationResults:
        """Perform comprehensive vectorization across all systems"""
        if not self._initialized:
            await self.initialize()
        
        start_time = datetime.utcnow()
        results = VectorizationResults(
            documents_processed=0,
            images_processed=0,
            security_relevant_images=0,
            security_reviews_completed=0,
            security_findings_generated=0,
            errors=[],
            start_time=start_time
        )
        
        try:
            logger.info("Starting comprehensive vectorization")
            
            # 1. Index integration documents
            if index_integrations:
                logger.info("Step 1: Indexing integration documents")
                integration_results = await self.index_integration_documents(
                    integration_names,
                    max_documents_per_integration=50
                )
                results.documents_processed += integration_results.documents_processed
                results.errors.extend(integration_results.errors)
            
            # 2. Perform security reviews
            if perform_security_reviews:
                logger.info("Step 2: Performing security reviews")
                
                # Get documents to review
                if security_review_document_ids:
                    review_docs = security_review_document_ids
                else:
                    # Get recently indexed documents
                    review_docs = await self._get_recent_documents_for_review(limit=10)
                
                for doc_id in review_docs:
                    try:
                        review_result = await self.perform_security_review_with_vectorization(doc_id)
                        if review_result['success']:
                            results.security_reviews_completed += 1
                            results.security_findings_generated += review_result['findings_count']
                            
                            # Add image analysis results
                            image_analysis = review_result.get('image_analysis', {})
                            results.images_processed += image_analysis.get('images_processed', 0)
                            results.security_relevant_images += image_analysis.get('security_relevant_images', 0)
                        else:
                            results.errors.append(f"Security review failed for {doc_id}: {review_result.get('error')}")
                    
                    except Exception as e:
                        error_msg = f"Error in security review for {doc_id}: {str(e)}"
                        logger.error(error_msg)
                        results.errors.append(error_msg)
            
            results.end_time = datetime.utcnow()
            
            logger.info("Comprehensive vectorization completed", {
                'duration_seconds': results.duration_seconds,
                'documents_processed': results.documents_processed,
                'security_reviews_completed': results.security_reviews_completed,
                'images_processed': results.images_processed,
                'security_relevant_images': results.security_relevant_images,
                'security_findings_generated': results.security_findings_generated,
                'errors_count': len(results.errors)
            })
            
        except Exception as e:
            logger.error(f"Failed to perform comprehensive vectorization: {e}")
            results.errors.append(str(e))
            results.end_time = datetime.utcnow()
        
        return results
    
    async def _get_recent_documents_for_review(self, limit: int = 10) -> List[str]:
        """Get recently indexed documents for security review"""
        try:
            # Search for recent documents in vector store
            if self.vector_service and self.vector_service.enabled:
                recent_docs = await self.vector_service.search_similar(
                    query="",
                    top_k=limit,
                    namespace="documents"
                )
                return [doc.get('id', '') for doc in recent_docs if doc.get('id')]
            else:
                # Fallback to database query
                from app.database import DocumentTable
                recent = self.db.query(DocumentTable)\
                    .filter(DocumentTable.status == "uploaded")\
                    .order_by(DocumentTable.uploaded_at.desc())\
                    .limit(limit)\
                    .all()
                return [doc.id for doc in recent]
                
        except Exception as e:
            logger.error(f"Failed to get recent documents for review: {e}")
            return []
    
    async def get_vectorization_status(self) -> Dict[str, Any]:
        """Get current vectorization status and statistics"""
        if not self._initialized:
            await self.initialize()
        
        status = {
            'vector_service_enabled': self.vector_service.enabled if self.vector_service else False,
            'integrations_loaded': len(self.integrations_manager.integrations) if self.integrations_manager else 0,
            'image_analysis_available': False,
            'index_stats': {}
        }
        
        # Check image analysis availability
        if self.vector_service and hasattr(self.vector_service, 'image_processor_available'):
            status['image_analysis_available'] = self.vector_service.image_processor_available
        
        # Get index statistics
        if self.vector_service and self.vector_service.enabled:
            try:
                status['index_stats'] = await self.vector_service.get_index_stats("documents")
            except Exception as e:
                logger.warning(f"Failed to get index stats: {e}")
        
        return status
    
    async def cleanup(self):
        """Cleanup resources"""
        try:
            if self.integrations_manager:
                await self.integrations_manager.cleanup()
            logger.info("Comprehensive vectorization service cleaned up")
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
