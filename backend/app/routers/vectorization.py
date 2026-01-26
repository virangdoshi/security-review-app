"""
API endpoints for comprehensive vectorization service
"""

from typing import Any, Dict, List, Optional

from app.database import get_db
from app.logging_config import get_logger
from app.services.comprehensive_vectorization_service import \
    ComprehensiveVectorizationService
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

logger = get_logger(__name__)
router = APIRouter(prefix="/vectorization", tags=["vectorization"])

# Pydantic models for requests/responses
class VectorizationStatusResponse(BaseModel):
    vector_service_enabled: bool
    integrations_loaded: int
    image_analysis_available: bool
    index_stats: Dict[str, Any]

class IndexDocumentRequest(BaseModel):
    document_id: str = Field(..., description="Document ID")
    filename: str = Field(..., description="Document filename")
    document_type: str = Field(..., description="Document type")
    file_size_bytes: int = Field(..., description="File size in bytes")
    content: Optional[str] = Field(None, description="Document content")
    file_path: Optional[str] = Field(None, description="File path")
    source_url: Optional[str] = Field(None, description="Source URL")

class IndexDocumentResponse(BaseModel):
    success: bool
    document_id: Optional[str] = None
    filename: Optional[str] = None
    document_type: Optional[str] = None
    message: str
    error: Optional[str] = None

class IndexIntegrationsRequest(BaseModel):
    integration_names: Optional[List[str]] = Field(None, description="Specific integrations to process")
    max_documents_per_integration: int = Field(100, description="Max documents per integration")

class SecurityReviewRequest(BaseModel):
    document_id: str = Field(..., description="Document ID to review")
    analysis_type: str = Field("comprehensive", description="Analysis type")
    options: Optional[Dict[str, Any]] = Field(None, description="Analysis options")

class SecurityReviewResponse(BaseModel):
    success: bool
    analysis_id: Optional[str] = None
    document_id: Optional[str] = None
    findings_count: Optional[int] = None
    confidence_score: Optional[float] = None
    image_analysis: Optional[Dict[str, Any]] = None
    components_count: Optional[int] = None
    threats_count: Optional[int] = None
    message: str
    error: Optional[str] = None

class ComprehensiveVectorizationRequest(BaseModel):
    index_integrations: bool = Field(True, description="Index integration documents")
    integration_names: Optional[List[str]] = Field(None, description="Specific integrations to process")
    perform_security_reviews: bool = Field(True, description="Perform security reviews")
    security_review_document_ids: Optional[List[str]] = Field(None, description="Specific documents to review")

class ComprehensiveVectorizationResponse(BaseModel):
    success: bool
    documents_processed: int
    images_processed: int
    security_relevant_images: int
    security_reviews_completed: int
    security_findings_generated: int
    duration_seconds: float
    errors: List[str]
    message: str

# Dependency to get vectorization service
async def get_vectorization_service(db: Session = Depends(get_db)) -> ComprehensiveVectorizationService:
    """Get comprehensive vectorization service instance"""
    service = ComprehensiveVectorizationService(db)
    await service.initialize()
    return service

@router.get("/status", response_model=VectorizationStatusResponse)
async def get_vectorization_status(
    service: ComprehensiveVectorizationService = Depends(get_vectorization_service)
):
    """Get current vectorization status and statistics"""
    try:
        status = await service.get_vectorization_status()
        return VectorizationStatusResponse(**status)
    except Exception as e:
        logger.error(f"Failed to get vectorization status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/index/document", response_model=IndexDocumentResponse)
async def index_document(
    request: IndexDocumentRequest,
    service: ComprehensiveVectorizationService = Depends(get_vectorization_service)
):
    """Index an uploaded document with full vectorization"""
    try:
        result = await service.index_uploaded_document(
            document_id=request.document_id,
            filename=request.filename,
            document_type=request.document_type,
            file_size_bytes=request.file_size_bytes,
            content=request.content,
            file_path=request.file_path,
            source_url=request.source_url
        )
        return IndexDocumentResponse(**result)
    except Exception as e:
        logger.error(f"Failed to index document: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/index/integrations")
async def index_integration_documents(
    request: IndexIntegrationsRequest,
    background_tasks: BackgroundTasks,
    service: ComprehensiveVectorizationService = Depends(get_vectorization_service)
):
    """Index documents from integrations with full vectorization"""
    try:
        # Run in background for large operations
        background_tasks.add_task(
            service.index_integration_documents,
            request.integration_names,
            request.max_documents_per_integration
        )
        
        return {
            "message": "Integration document indexing started in background",
            "integration_names": request.integration_names,
            "max_documents_per_integration": request.max_documents_per_integration
        }
    except Exception as e:
        logger.error(f"Failed to start integration indexing: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/security-review", response_model=SecurityReviewResponse)
async def perform_security_review(
    request: SecurityReviewRequest,
    service: ComprehensiveVectorizationService = Depends(get_vectorization_service)
):
    """Perform security review with full vectorization and image processing"""
    try:
        result = await service.perform_security_review_with_vectorization(
            document_id=request.document_id,
            analysis_type=request.analysis_type,
            options=request.options
        )
        return SecurityReviewResponse(**result)
    except Exception as e:
        logger.error(f"Failed to perform security review: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/comprehensive", response_model=ComprehensiveVectorizationResponse)
async def perform_comprehensive_vectorization(
    request: ComprehensiveVectorizationRequest,
    background_tasks: BackgroundTasks,
    service: ComprehensiveVectorizationService = Depends(get_vectorization_service)
):
    """Perform comprehensive vectorization across all systems"""
    try:
        # For comprehensive operations, run in background
        if request.index_integrations or request.perform_security_reviews:
            background_tasks.add_task(
                _run_comprehensive_vectorization,
                service,
                request
            )
            
            return {
                "success": True,
                "documents_processed": 0,
                "images_processed": 0,
                "security_relevant_images": 0,
                "security_reviews_completed": 0,
                "security_findings_generated": 0,
                "duration_seconds": 0.0,
                "errors": [],
                "message": "Comprehensive vectorization started in background"
            }
        else:
            # If no operations requested, return immediately
            return ComprehensiveVectorizationResponse(
                success=True,
                documents_processed=0,
                images_processed=0,
                security_relevant_images=0,
                security_reviews_completed=0,
                security_findings_generated=0,
                duration_seconds=0.0,
                errors=[],
                message="No operations requested"
            )
            
    except Exception as e:
        logger.error(f"Failed to start comprehensive vectorization: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def _run_comprehensive_vectorization(
    service: ComprehensiveVectorizationService,
    request: ComprehensiveVectorizationRequest
):
    """Background task for comprehensive vectorization"""
    try:
        results = await service.perform_comprehensive_vectorization(
            index_integrations=request.index_integrations,
            integration_names=request.integration_names,
            perform_security_reviews=request.perform_security_reviews,
            security_review_document_ids=request.security_review_document_ids
        )
        
        logger.info("Background comprehensive vectorization completed", {
            'documents_processed': results.documents_processed,
            'security_reviews_completed': results.security_reviews_completed,
            'images_processed': results.images_processed,
            'errors_count': len(results.errors)
        })
        
    except Exception as e:
        logger.error(f"Background comprehensive vectorization failed: {e}")

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "comprehensive_vectorization"}

@router.post("/cleanup")
async def cleanup(
    service: ComprehensiveVectorizationService = Depends(get_vectorization_service)
):
    """Cleanup vectorization service resources"""
    try:
        await service.cleanup()
        return {"message": "Vectorization service cleanup completed"}
    except Exception as e:
        logger.error(f"Failed to cleanup vectorization service: {e}")
        raise HTTPException(status_code=500, detail=str(e))
