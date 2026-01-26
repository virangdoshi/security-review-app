import traceback
import uuid
import os
from datetime import datetime
from typing import List

from app.database import SessionLocal, get_db
from app.logging_config import get_request_aware_logger
from app.models import AnalysisRequest, AnalysisResponse
from app.rate_limit import limiter
from app.services.analysis_service import AnalysisService
from app.services.optimized_analysis_service import OptimizedAnalysisService
from app.services.document_service import DocumentService
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

router = APIRouter()
logger = get_request_aware_logger(__name__)


async def _run_analysis_background(
    analysis_id: str,
    document_id: str,
    analysis_type: str,
    options: dict,
    user_id: str = "default",
):
    """Background task with proper resource management and detailed logging"""
    bg_logger = get_request_aware_logger(__name__ + ".background")
    
    bg_logger.info("Starting background analysis task", {
        "analysis_id": analysis_id,
        "document_id": document_id,
        "analysis_type": analysis_type,
        "user_id": user_id,
        "options_keys": list(options.keys()) if options else []
    })
    
    db = SessionLocal()
    try:
        # Log database session creation
        bg_logger.debug("Database session created for background analysis", {
            "analysis_id": analysis_id
        })
        
        # Choose analysis service based on environment variable
        use_optimized = os.getenv("USE_OPTIMIZED_ANALYSIS", "true").lower() == "true"
        
        if use_optimized:
            service = OptimizedAnalysisService(db, user_id=user_id)
            bg_logger.info("Using OptimizedAnalysisService for faster analysis", {
                "analysis_id": analysis_id,
                "service_class": service.__class__.__name__
            })
        else:
            service = AnalysisService(db, user_id=user_id)
            bg_logger.info("Using standard AnalysisService", {
                "analysis_id": analysis_id,
                "service_class": service.__class__.__name__
            })
        
        await service.perform_analysis(analysis_id, document_id, analysis_type, options)
        
        bg_logger.info("Background analysis completed successfully", {
            "analysis_id": analysis_id,
            "document_id": document_id
        })
        
    except Exception as e:
        bg_logger.error("Background analysis failed", {
            "analysis_id": analysis_id,
            "document_id": document_id,
            "analysis_type": analysis_type,
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        
        # Update analysis status to failed
        try:
            from app.database import AnalysisTable
            analysis = db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            if analysis:
                old_status = analysis.status
                analysis.status = "failed"
                analysis.findings = [{"error": str(e), "type": "system_error", "timestamp": datetime.utcnow().isoformat()}]
                db.commit()
                
                bg_logger.info("Analysis status updated to failed", {
                    "analysis_id": analysis_id,
                    "old_status": old_status,
                    "new_status": "failed",
                    "error_recorded": str(e)[:200] + "..." if len(str(e)) > 200 else str(e)
                })
            else:
                bg_logger.warning("Analysis record not found for status update", {
                    "analysis_id": analysis_id
                })
                
        except Exception as commit_error:
            bg_logger.error("Failed to update analysis status", {
                "analysis_id": analysis_id,
                "commit_error": str(commit_error),
                "commit_error_type": type(commit_error).__name__,
                "original_error": str(e),
                "stack_trace": traceback.format_exc()
            })
            db.rollback()
            
    finally:
        db.close()
        bg_logger.debug("Database session closed", {
            "analysis_id": analysis_id
        })

@router.post("/analyze", response_model=AnalysisResponse)
@limiter.limit("10/minute")
async def analyze_document(
    request: Request,
    analysis_request: AnalysisRequest,
    background_tasks: BackgroundTasks,
    db=Depends(get_db)
):
    """
    Analyze a document for security design issues with comprehensive logging
    """
    logger.info("Analysis request received", {
        "document_id": analysis_request.document_id,
        "analysis_type": analysis_request.analysis_type,
        "options_provided": bool(analysis_request.options),
        "options_keys": list(analysis_request.options.keys()) if analysis_request.options else []
    })
    
    try:
        # Input validation with detailed logging
        logger.debug("Starting input validation", {
            "document_id": analysis_request.document_id,
            "analysis_type": analysis_request.analysis_type
        })
        
        if not analysis_request.document_id or len(analysis_request.document_id.strip()) == 0:
            logger.warning("Invalid document_id provided", {
                "document_id": analysis_request.document_id,
                "length": len(analysis_request.document_id) if analysis_request.document_id else 0,
                "is_empty": not analysis_request.document_id or len(analysis_request.document_id.strip()) == 0
            })
            raise HTTPException(status_code=400, detail="document_id is required and cannot be empty")
        
        if len(analysis_request.document_id) > 255:
            logger.warning("Document ID too long", {
                "document_id": analysis_request.document_id,
                "length": len(analysis_request.document_id),
                "max_allowed": 255
            })
            raise HTTPException(status_code=400, detail="document_id cannot exceed 255 characters")
        
        if not analysis_request.analysis_type or len(analysis_request.analysis_type.strip()) == 0:
            logger.warning("Invalid analysis_type provided", {
                "analysis_type": analysis_request.analysis_type,
                "length": len(analysis_request.analysis_type) if analysis_request.analysis_type else 0,
                "is_empty": not analysis_request.analysis_type or len(analysis_request.analysis_type.strip()) == 0
            })
            raise HTTPException(status_code=400, detail="analysis_type is required and cannot be empty")
        
        # Validate and normalize analysis_type
        valid_types = ["security", "threat_modeling", "compliance", "comprehensive", "security_review"]
        if analysis_request.analysis_type not in valid_types:
            logger.warning("Invalid analysis_type provided", {
                "analysis_type": analysis_request.analysis_type,
                "valid_types": valid_types
            })
            raise HTTPException(
                status_code=400, 
                detail=f"Invalid analysis_type. Must be one of: {', '.join(valid_types)}"
            )
        
        # Normalize 'security_review' to 'security' for backward compatibility
        normalized_analysis_type = "security" if analysis_request.analysis_type == "security_review" else analysis_request.analysis_type
        
        logger.info("Input validation passed", {
            "normalized_analysis_type": normalized_analysis_type,
            "original_analysis_type": analysis_request.analysis_type
        })
        
        # Verify document exists with detailed logging
        logger.debug("Verifying document exists", {
            "document_id": analysis_request.document_id
        })
        
        doc_service = DocumentService(db)
        document = await doc_service.get_document(analysis_request.document_id)
        
        if not document:
            logger.warning("Document not found", {
                "document_id": analysis_request.document_id,
                "search_attempted": True
            })
            raise HTTPException(status_code=404, detail="Document not found")
        
        logger.info("Document verified", {
            "document_id": analysis_request.document_id,
            "document_title": getattr(document, 'title', 'Unknown'),
            "document_type": type(document).__name__
        })
        
        # Start analysis with service creation logging
        logger.debug("Creating AnalysisService", {
            "user_id": "default"  # TODO: Get from auth
        })
        
        analysis_service = AnalysisService(db, user_id="default")  # TODO: Get from auth
        analysis_id = str(uuid.uuid4())
        
        logger.info("AnalysisService created", {
            "analysis_id": analysis_id,
            "service_class": analysis_service.__class__.__name__
        })

        # Get document title with error handling
        try:
            # First try SQL database for document title (faster and more reliable)
            from app.database import DocumentTable
            document_record = db.query(DocumentTable).filter(DocumentTable.id == analysis_request.document_id).first()
            
            if document_record and document_record.filename:
                document_title = document_record.filename
                logger.debug("Retrieved document title from SQL", {
                    "analysis_id": analysis_id,
                    "document_title": document_title,
                    "source": "SQL"
                })
            else:
                # Fallback to Pinecone if SQL doesn't have it
                document_service = DocumentService(db)
                document = await document_service.get_document(analysis_request.document_id)
                document_title = document.filename if document else f"Document {analysis_request.document_id}"
                
                logger.debug("Retrieved document title from Pinecone fallback", {
                    "analysis_id": analysis_id,
                    "document_title": document_title,
                    "found_in_pinecone": document is not None
                })
            
        except Exception as title_error:
            logger.warning("Failed to retrieve document title, using default", {
                "analysis_id": analysis_id,
                "error": str(title_error),
                "error_type": type(title_error).__name__
            })
            document_title = f"Document {analysis_request.document_id}"
        
        # Create placeholder response with detailed logging
        logger.debug("Creating placeholder analysis response", {
            "analysis_id": analysis_id,
            "document_id": analysis_request.document_id
        })
        
        placeholder = AnalysisResponse(
            analysis_id=analysis_id,
            document_id=analysis_request.document_id,
            document_title=document_title,
            timestamp=datetime.utcnow(),
            components=[],
            threats=[],
            findings=[],
            detailed_risks=[],
            gap_analysis={"missing_information": [], "unclear_requirements": [], "security_gaps": []},
            summary={"executive_summary": "Analysis started...", "key_findings": [], "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "low"}, "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "non_compliant"}},
            confidence_score=0.0,
            analysis_metadata={"analysis_version": "2.1.0", "frameworks_used": [], "analysis_duration": 0, "reviewer_confidence": "Low"},
            raw_llm_output="Analysis started..."
        )
        
        await analysis_service._save_analysis(placeholder)
        
        logger.info("Placeholder analysis saved", {
            "analysis_id": analysis_id,
            "document_id": analysis_request.document_id
        })
        
        # Run analysis in background with logging
        logger.debug("Adding background task", {
            "analysis_id": analysis_id,
            "background_tasks_count": len(background_tasks.tasks) if hasattr(background_tasks, 'tasks') else 'unknown'
        })
        
        background_tasks.add_task(
            _run_analysis_background,
            analysis_id,
            analysis_request.document_id,
            normalized_analysis_type,
            analysis_request.options or {},
            "default"
        )
        
        logger.info("Background analysis task scheduled", {
            "analysis_id": analysis_id,
            "document_id": analysis_request.document_id,
            "analysis_type": normalized_analysis_type
        })
        
        # Return initial response
        logger.info("Analysis request accepted, returning initial response", {
            "analysis_id": analysis_id,
            "document_id": analysis_request.document_id,
            "status": "started"
        })
        
        return placeholder
        
    except HTTPException as http_exc:
        logger.warning("HTTP exception in analysis request", {
            "status_code": http_exc.status_code,
            "detail": http_exc.detail,
            "document_id": analysis_request.document_id if analysis_request else None
        })
        raise
        
    except Exception as e:
        logger.error("Unhandled error starting analysis", {
            "document_id": analysis_request.document_id if analysis_request else None,
            "analysis_type": analysis_request.analysis_type if analysis_request else None,
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@router.get("/analyze/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis_result(
    analysis_id: str,
    db=Depends(get_db)
):
    """
    Get the result of a document analysis
    """
    try:
        analysis_service = AnalysisService(db)
        result = await analysis_service.get_analysis(analysis_id)
        
        if not result:
            raise HTTPException(status_code=404, detail="Analysis not found")
            
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error retrieving analysis")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve analysis: {str(e)}")

@router.get("/analyze/{analysis_id}/status")
async def get_analysis_status(
    analysis_id: str,
    db=Depends(get_db)
):
    """
    Get the status of an ongoing analysis
    """
    try:
        analysis_service = AnalysisService(db)
        status = await analysis_service.get_analysis_status(analysis_id)
        
        if not status:
            raise HTTPException(status_code=404, detail="Analysis not found")
            
        return status
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error retrieving analysis status")
        raise HTTPException(status_code=500, detail=f"Failed to get analysis status: {str(e)}")

@router.get("/analyses", response_model=List[AnalysisResponse])
async def list_analyses(
    skip: int = 0,
    limit: int = 50,
    db=Depends(get_db)
):
    """
    List all analyses
    """
    try:
        analysis_service = AnalysisService(db)
        analyses = await analysis_service.list_analyses(skip, limit)
        return analyses
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error listing analyses")
        raise HTTPException(status_code=500, detail=f"Failed to list analyses: {str(e)}")

@router.delete("/analyses/{analysis_id}")
async def delete_analysis(
    analysis_id: str,
    db=Depends(get_db)
):
    """
    Delete an analysis
    """
    try:
        analysis_service = AnalysisService(db)
        success = await analysis_service.delete_analysis(analysis_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Analysis not found")
            
        return {"message": "Analysis deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error deleting analysis")
        raise HTTPException(status_code=500, detail=f"Failed to delete analysis: {str(e)}")
