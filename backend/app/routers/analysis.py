import asyncio
import traceback
import uuid
import os
from datetime import datetime, timedelta
from typing import List

from app.database import SessionLocal, get_db
from app.logging_config import get_request_aware_logger
from app.models import AnalysisRequest, AnalysisResponse, Finding, Priority, SourceType
from app.rate_limit import limiter
from app.services.analysis_service import AnalysisService
from app.services.document_service import DocumentService
from app.services.vector_service import VectorService
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import text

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
    import sys
    bg_logger = get_request_aware_logger(__name__ + ".background")
    
    bg_logger.info("=== STARTING BACKGROUND ANALYSIS TASK ===", {
        "analysis_id": analysis_id,
        "document_id": document_id,
        "analysis_type": analysis_type,
        "user_id": user_id,
        "options_keys": list(options.keys()) if options else [],
        "python_version": sys.version,
        "task_started": datetime.utcnow().isoformat()
    })
    
    # Create new database session for background task
    db = SessionLocal()
    try:
        # Test database connection
        bg_logger.debug("Testing database connection", {
            "analysis_id": analysis_id
        })
        db.execute(text("SELECT 1"))
        bg_logger.info("Database connection successful", {
            "analysis_id": analysis_id
        })
        
        # Always use enhanced analysis service (now includes one-shot optimization)
        use_optimized = True
        
        bg_logger.info("Creating enhanced analysis service (one-shot optimization)", {
            "analysis_id": analysis_id,
            "use_optimized": use_optimized
        })
        
        service = AnalysisService(db, user_id=user_id)
        bg_logger.info("Using AnalysisService (one-shot optimization enabled)", {
            "analysis_id": analysis_id,
            "service_class": service.__class__.__name__
        })
        
        # Update analysis status to 'processing'
        bg_logger.info("Updating analysis status to processing", {
            "analysis_id": analysis_id
        })
        
        try:
            from app.database import AnalysisTable
            analysis_record = db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            if analysis_record:
                analysis_record.status = "processing"
                analysis_record.started_at = datetime.utcnow()
                db.commit()
                bg_logger.info("Analysis status updated to processing", {
                    "analysis_id": analysis_id,
                    "record_found": True
                })
            else:
                bg_logger.warning("Analysis record not found for status update", {
                    "analysis_id": analysis_id
                })
        except Exception as status_err:
            bg_logger.error("Failed to update analysis status", {
                "analysis_id": analysis_id,
                "error": str(status_err),
                "error_type": type(status_err).__name__
            })
        
        # Perform the actual analysis
        bg_logger.info("Starting analysis performance", {
            "analysis_id": analysis_id,
            "analysis_started": datetime.utcnow().isoformat()
        })
        
        result = await service.perform_analysis(analysis_id, document_id, analysis_type, options)
        
        bg_logger.info("=== BACKGROUND ANALYSIS COMPLETED SUCCESSFULLY ===", {
            "analysis_id": analysis_id,
            "document_id": document_id,
            "findings_count": len(result.findings) if result else 0,
            "components_count": len(result.components) if result else 0,
            "confidence_score": result.confidence_score if result else 0.0,
            "completed_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        bg_logger.error("=== BACKGROUND ANALYSIS FAILED ===", {
            "analysis_id": analysis_id,
            "document_id": document_id,
            "error": str(e)[:200] + "..." if len(str(e)) > 200 else str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc(),
            "failed_at": datetime.utcnow().isoformat()
        })
        
        # Update analysis status to failed
        try:
            from app.database import AnalysisTable
            from app.models import Finding, Priority, SourceType
            analysis_record = db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            if analysis_record:
                old_status = analysis_record.status
                analysis_record.status = "failed"
                analysis_record.completed_at = datetime.utcnow()
                analysis_record.confidence_score = 0.0
                analysis_record.summary = {
                    "executive_summary": f"Analysis failed due to: {str(e)[:500]}",
                    "key_findings": [],
                    "risk_overview": {
                        "critical_count": 0,
                        "high_count": 0,
                        "medium_count": 0,
                        "low_count": 0,
                        "overall_risk_level": "unknown",
                    },
                    "compliance_status": {
                        "compliant_areas": [],
                        "non_compliant_areas": [],
                        "overall_status": "unknown",
                    },
                }
                meta = analysis_record.analysis_metadata if isinstance(analysis_record.analysis_metadata, dict) else {}
                meta["error_details"] = str(e)[:500] + ("..." if len(str(e)) > 500 else "")
                meta["error_type"] = type(e).__name__
                meta["failed_at"] = datetime.utcnow().isoformat()
                analysis_record.analysis_metadata = meta
                
                # Create a proper Finding object for the error
                error_finding = Finding(
                    id=str(uuid.uuid4()),
                    title="Analysis Failed",
                    description=str(e)[:500] + "..." if len(str(e)) > 500 else str(e),
                    severity="medium",
                    priority="P2",
                    source_type="internal_mandatory",
                    recommendation="Please check the logs for more details and try again."
                )
                
                # IMPORTANT: AnalysisTable.findings is a JSON column; store plain dicts.
                analysis_record.findings = [error_finding.model_dump()]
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
        # Always close the database session
        try:
            db.close()
            bg_logger.debug("Database session closed", {
                "analysis_id": analysis_id
            })
        except Exception as close_err:
            bg_logger.error("Failed to close database session", {
                "analysis_id": analysis_id,
                "close_error": str(close_err)
            })


async def _monitor_analysis_timeout(analysis_id: str, timeout_seconds: int):
    """Monitor analysis and mark as failed if it times out"""
    import asyncio
    
    bg_logger = get_request_aware_logger(__name__ + ".timeout_monitor")
    
    bg_logger.info("Starting analysis timeout monitoring", {
        "analysis_id": analysis_id,
        "timeout_seconds": timeout_seconds
    })
    
    # Wait for the timeout period
    await asyncio.sleep(timeout_seconds)
    
    # Check if analysis is still pending/processing
    db = SessionLocal()
    try:
        from app.database import AnalysisTable
        analysis_record = db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
        
        if analysis_record and analysis_record.status in ["pending", "processing"]:
            # Mark as failed due to timeout
            old_status = analysis_record.status
            analysis_record.status = "failed"
            analysis_record.completed_at = datetime.utcnow()
            analysis_record.confidence_score = 0.0
            analysis_record.summary = {
                "executive_summary": f"Analysis failed due to timeout after {timeout_seconds} seconds.",
                "key_findings": [],
                "risk_overview": {
                    "critical_count": 0,
                    "high_count": 0,
                    "medium_count": 0,
                    "low_count": 0,
                    "overall_risk_level": "unknown",
                },
                "compliance_status": {
                    "compliant_areas": [],
                    "non_compliant_areas": [],
                    "overall_status": "unknown",
                },
            }
            timeout_meta = analysis_record.analysis_metadata if isinstance(analysis_record.analysis_metadata, dict) else {}
            timeout_meta["error_details"] = f"Analysis timed out after {timeout_seconds} seconds"
            timeout_meta["error_type"] = "timeout_error"
            timeout_meta["failed_at"] = datetime.utcnow().isoformat()
            analysis_record.analysis_metadata = timeout_meta
            analysis_record.findings = [{
                "error": f"Analysis timed out after {timeout_seconds} seconds",
                "type": "timeout_error",
                "timestamp": datetime.utcnow().isoformat()
            }]
            analysis_record.duration_seconds = timeout_seconds
            db.commit()
            
            bg_logger.warning("Analysis marked as failed due to timeout", {
                "analysis_id": analysis_id,
                "old_status": old_status,
                "new_status": "failed",
                "timeout_seconds": timeout_seconds,
                "failed_at": datetime.utcnow().isoformat()
            })
        else:
            bg_logger.info("Analysis completed before timeout, no action needed", {
                "analysis_id": analysis_id,
                "current_status": analysis_record.status if analysis_record else "not_found"
            })
            
    except Exception as e:
        bg_logger.error("Failed to monitor analysis timeout", {
            "analysis_id": analysis_id,
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        db.rollback()
    finally:
        db.close()
        bg_logger.debug("Timeout monitor database session closed", {
            "analysis_id": analysis_id
        })


async def _mark_stuck_analyses_as_failed():
    """Mark analyses that have been stuck too long as failed"""
    bg_logger = get_request_aware_logger(__name__ + ".stuck_analysis_monitor")
    
    bg_logger.info("Starting stuck analysis cleanup")
    
    db = SessionLocal()
    try:
        from app.database import AnalysisTable
        
        # Find analyses stuck in pending/processing for more than 10 minutes
        cutoff_time = datetime.utcnow() - timedelta(minutes=10)
        
        stuck_analyses = db.query(AnalysisTable).filter(
            AnalysisTable.status.in_(["pending", "processing"]),
            AnalysisTable.timestamp < cutoff_time
        ).all()
        
        bg_logger.info(f"Found {len(stuck_analyses)} stuck analyses", {
            "cutoff_time": cutoff_time.isoformat(),
            "stuck_count": len(stuck_analyses)
        })
        
        for analysis in stuck_analyses:
            old_status = analysis.status
            analysis.status = "failed"
            analysis.completed_at = datetime.utcnow()
            analysis.findings = [{
                "error": "Analysis was stuck and marked as failed by cleanup process",
                "type": "stuck_analysis_error", 
                "timestamp": datetime.utcnow().isoformat(),
                "original_status": old_status,
                "stuck_duration_minutes": (datetime.utcnow() - analysis.timestamp).total_seconds() / 60
            }]
            analysis.duration_seconds = (datetime.utcnow() - analysis.timestamp).total_seconds()
            
            bg_logger.warning("Marked stuck analysis as failed", {
                "analysis_id": analysis.id,
                "old_status": old_status,
                "new_status": "failed",
                "stuck_duration_minutes": (datetime.utcnow() - analysis.timestamp).total_seconds() / 60
            })
        
        if stuck_analyses:
            db.commit()
            bg_logger.info(f"Successfully marked {len(stuck_analyses)} stuck analyses as failed")
        else:
            bg_logger.info("No stuck analyses found")
            
    except Exception as e:
        bg_logger.error("Failed to mark stuck analyses as failed", {
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        db.rollback()
    finally:
        db.close()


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
        
        # Start analysis with enhanced service (now includes one-shot optimization)
        logger.debug("Creating AnalysisService (with one-shot optimization)", {
            "user_id": "default"  # TODO: Get from auth
        })
        
        analysis_service = AnalysisService(db, user_id="default")  # TODO: Get from auth
        analysis_id = str(uuid.uuid4())
        
        logger.info("AnalysisService created (one-shot optimization enabled)", {
            "analysis_id": analysis_id,
            "service_class": analysis_service.__class__.__name__
        })

        # Document already verified via doc_service.get_document (Pinecone); use its title
        document_title = getattr(document, "filename", None) or getattr(document, "title", None) or f"Document {analysis_request.document_id}"
        logger.debug("Using document title from Pinecone-backed get_document", {
            "analysis_id": analysis_id,
            "document_title": document_title,
        })
        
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
            status="pending",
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
        
        # Check if synchronous analysis is requested
        use_sync = analysis_request.options and analysis_request.options.get("sync", False)
        
        logger.info(f"🔍 Sync check: use_sync={use_sync}, options={analysis_request.options}")
        
        if use_sync:
            logger.info("=== RUNNING SYNCHRONOUS ANALYSIS ===", {
                "analysis_id": analysis_id,
                "document_id": analysis_request.document_id,
                "analysis_type": normalized_analysis_type
            })
            
            try:
                # Save placeholder first for synchronous analysis too
                logger.info("Saving placeholder for synchronous analysis...")
                await analysis_service._save_analysis(placeholder)
                
                # Perform analysis synchronously
                logger.info("Calling perform_analysis...")
                result = await analysis_service.perform_analysis(
                    analysis_id, 
                    analysis_request.document_id, 
                    normalized_analysis_type, 
                    analysis_request.options or {}
                )
                
                logger.info("✅ Synchronous analysis completed successfully", {
                    "analysis_id": analysis_id,
                    "findings_count": len(result.findings) if result else 0,
                    "components_count": len(result.components) if result else 0,
                    "confidence_score": result.confidence_score if result else 0.0
                })
                
                logger.info(f"🎉 Returning synchronous result with {len(result.findings)} findings")
                return result
                
            except Exception as sync_err:
                logger.error("❌ Synchronous analysis failed", {
                    "analysis_id": analysis_id,
                    "error": str(sync_err),
                    "error_type": type(sync_err).__name__,
                    "stack_trace": traceback.format_exc()
                })
                raise HTTPException(status_code=500, detail=f"Synchronous analysis failed: {str(sync_err)}")
        
        logger.info("⏭️ Sync not requested, proceeding with background analysis")
        
        # For background analysis, save placeholder first
        await analysis_service._save_analysis(placeholder)
        
        logger.info("Placeholder analysis saved", {
            "analysis_id": analysis_id,
            "document_id": analysis_request.document_id
        })
        
        # Run analysis in background with enhanced logging
        logger.info("=== SCHEDULING BACKGROUND TASK ===", {
            "analysis_id": analysis_id,
            "document_id": analysis_request.document_id,
            "analysis_type": normalized_analysis_type,
            "background_tasks_count": len(background_tasks.tasks) if hasattr(background_tasks, 'tasks') else 'unknown',
            "task_function": "_run_analysis_background"
        })
        
        try:
            background_tasks.add_task(
                _run_analysis_background,
                analysis_id,
                analysis_request.document_id,
                normalized_analysis_type,
                analysis_request.options or {},
                "default"
            )
            
            logger.info("✅ Background analysis task scheduled successfully", {
                "analysis_id": analysis_id,
                "document_id": analysis_request.document_id,
                "analysis_type": normalized_analysis_type,
                "scheduled_at": datetime.utcnow().isoformat()
            })
            
        except Exception as task_err:
            logger.error("❌ Failed to schedule background task", {
                "analysis_id": analysis_id,
                "error": str(task_err),
                "error_type": type(task_err).__name__,
                "stack_trace": traceback.format_exc()
            })
            raise HTTPException(status_code=500, detail=f"Failed to schedule analysis: {str(task_err)}")
        
        # Add timeout monitoring for failed analyses
        logger.info("Setting up analysis timeout monitoring", {
            "analysis_id": analysis_id,
            "timeout_seconds": 300  # 5 minutes
        })
        
        # Schedule a timeout check task
        background_tasks.add_task(
            _monitor_analysis_timeout,
            analysis_id,
            300  # 5 minute timeout
        )
        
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
        logger.error("🚨 UNHANDLED ERROR IN ANALYSIS REQUEST", {
            "document_id": analysis_request.document_id if analysis_request else None,
            "analysis_type": analysis_request.analysis_type if analysis_request else None,
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        # Return placeholder with error info instead of raising exception
        placeholder.findings = [Finding(
            id=str(uuid.uuid4()),
            title="Analysis Error",
            description=f"Analysis failed: {str(e)}",
            severity="high",
            priority=Priority.P0,
            source_type=SourceType.INTERNAL_MANDATORY
        )]
        return placeholder


@router.post("/cleanup-stuck-analyses")
async def cleanup_stuck_analyses():
    """Manual endpoint to clean up stuck analyses"""
    try:
        await _mark_stuck_analyses_as_failed()
        return {"message": "Stuck analysis cleanup completed"}
    except Exception as e:
        logger.error("Failed to run stuck analysis cleanup", {
            "error": str(e),
            "error_type": type(e).__name__
        })
        raise HTTPException(status_code=500, detail=f"Cleanup failed: {str(e)}")


@router.get("/analyze/{analysis_id}", response_model=AnalysisResponse)
async def get_analysis_result(
    analysis_id: str,
    db=Depends(get_db)
):
    """
    Get the result of a document analysis
    """
    logger.info("=== GET ANALYSIS RESULT REQUEST ===", {
        "analysis_id": analysis_id,
        "request_time": datetime.utcnow().isoformat()
    })
    
    try:
        analysis_service = AnalysisService(db)
        result = await analysis_service.get_analysis(analysis_id)
        
        if not result:
            logger.warning("Analysis not found", {
                "analysis_id": analysis_id
            })
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        logger.info("✅ Analysis result retrieved successfully", {
            "analysis_id": analysis_id,
            "findings_count": len(result.findings) if result else 0,
            "components_count": len(result.components) if result else 0,
            "confidence_score": result.confidence_score if result else 0.0,
            "status": getattr(result, 'status', 'unknown')
        })
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("❌ Unhandled error retrieving analysis", {
            "analysis_id": analysis_id,
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        raise HTTPException(status_code=500, detail=f"Failed to retrieve analysis: {str(e)}")


@router.get("/analyze/{analysis_id}/status")
async def get_analysis_status(
    analysis_id: str,
    db=Depends(get_db)
):
    """
    Get the status of an ongoing analysis
    """
    logger.info("=== GET ANALYSIS STATUS REQUEST ===", {
        "analysis_id": analysis_id,
        "request_time": datetime.utcnow().isoformat()
    })
    
    try:
        # Fast path: status checks should be lightweight and never hydrate full
        # analysis payloads during processing.
        from app.database import AnalysisTable
        record = (
            db.query(
                AnalysisTable.id,
                AnalysisTable.status,
                AnalysisTable.timestamp,
                AnalysisTable.started_at,
                AnalysisTable.completed_at,
                AnalysisTable.duration_seconds,
                AnalysisTable.setup_duration_seconds,
                AnalysisTable.processing_duration_seconds,
                AnalysisTable.confidence_score,
                AnalysisTable.findings,
                AnalysisTable.components,
                AnalysisTable.summary,
                AnalysisTable.analysis_metadata,
            )
            .filter(AnalysisTable.id == analysis_id)
            .first()
        )
        if not record:
            logger.warning("Analysis not found for status check", {"analysis_id": analysis_id})
            raise HTTPException(status_code=404, detail="Analysis not found")

        db_status = (record.status or "unknown").lower()
        confidence_score = float(record.confidence_score or 0.0)
        now = datetime.utcnow()
        started_at = record.started_at or record.timestamp
        completed_at = record.completed_at
        if started_at:
            end_time = completed_at or now
            elapsed_seconds = max((end_time - started_at).total_seconds(), 0.0)
        else:
            elapsed_seconds = None

        setup_duration_seconds = (
            float(record.setup_duration_seconds)
            if record.setup_duration_seconds is not None
            else None
        )
        processing_duration_seconds = (
            float(record.processing_duration_seconds)
            if record.processing_duration_seconds is not None
            else None
        )
        total_duration_seconds = (
            float(record.duration_seconds)
            if record.duration_seconds is not None
            else elapsed_seconds
        )

        pipeline_metrics = None
        failure_reason = None
        if isinstance(record.analysis_metadata, dict):
            maybe_pipeline = record.analysis_metadata.get("pipeline")
            if isinstance(maybe_pipeline, dict):
                pipeline_metrics = maybe_pipeline
            # Prefer explicit error metadata persisted by analysis_service.
            failure_reason = (
                record.analysis_metadata.get("error_details")
                or record.analysis_metadata.get("user_friendly")
                or record.analysis_metadata.get("error")
            )
        if not failure_reason and isinstance(record.summary, dict):
            executive = str(record.summary.get("executive_summary", "") or "").strip()
            if executive.lower().startswith("analysis failed"):
                failure_reason = executive

        # While running, avoid touching large JSON payloads to keep this route
        # responsive even under heavy analysis load.
        if db_status in ("pending", "processing", "in_progress", "running"):
            findings_count = 0
            components_count = 0
            final_status = "processing"
        else:
            findings_count = len(record.findings) if isinstance(record.findings, list) else 0
            components_count = len(record.components) if isinstance(record.components, list) else 0
            if db_status in ("completed", "failed"):
                final_status = db_status
            else:
                final_status = "completed" if (findings_count > 0 or components_count > 0) else "unknown"

        logger.info(
            "✅ Analysis status retrieved successfully",
            {
                "analysis_id": analysis_id,
                "status": final_status,
                "findings_count": findings_count,
                "components_count": components_count,
                "confidence_score": confidence_score,
                "started_at": started_at.isoformat() if started_at else None,
                "completed_at": completed_at.isoformat() if completed_at else None,
                "elapsed_seconds": elapsed_seconds,
                "setup_duration_seconds": setup_duration_seconds,
                "processing_duration_seconds": processing_duration_seconds,
                "total_duration_seconds": total_duration_seconds,
                "failure_reason": failure_reason,
            },
        )

        message = f"Analysis {final_status}"
        if final_status == "failed" and failure_reason:
            message = failure_reason

        return {
            "analysis_id": analysis_id,
            "status": final_status,
            "findings_count": findings_count,
            "components_count": components_count,
            "confidence_score": confidence_score,
            "started_at": started_at.isoformat() if started_at else None,
            "completed_at": completed_at.isoformat() if completed_at else None,
            "timing": {
                "elapsed_seconds": elapsed_seconds,
                "setup_duration_seconds": setup_duration_seconds,
                "processing_duration_seconds": processing_duration_seconds,
                "total_duration_seconds": total_duration_seconds,
            },
            "pipeline": pipeline_metrics,
            "failure_reason": failure_reason,
            "message": message,
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("❌ Unhandled error retrieving analysis status", {
            "analysis_id": analysis_id,
            "error": str(e),
            "error_type": type(e).__name__,
            "stack_trace": traceback.format_exc()
        })
        raise HTTPException(status_code=500, detail=f"Failed to get analysis status: {str(e)}")


@router.get("/search")
async def search_analyses(
    q: str = Query(..., description="Semantic search query over analysis summaries and findings"),
    top_k: int = Query(20, ge=1, le=50),
    db=Depends(get_db),
):
    """Search analyses by semantic similarity (Pinecone index). Returns full analyses from SQL."""
    try:
        vector_service = VectorService()
        if not vector_service.enabled:
            raise HTTPException(status_code=503, detail="Search service not available")
        hits = await vector_service.search_analyses(query=q, top_k=top_k)
        if not hits:
            return {"analyses": [], "total": 0}
        analysis_service = AnalysisService(db)
        analyses = []
        for h in hits:
            aid = h.get("analysis_id")
            if not aid:
                continue
            analysis = await analysis_service.get_analysis(aid)
            if analysis:
                analyses.append({"analysis": analysis, "score": h.get("score", 0.0), "metadata": h.get("metadata", {})})
        return {"analyses": analyses, "total": len(analyses)}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Search analyses failed")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")


@router.get("/analyses")
async def list_analyses(
    skip: int = 0,
    limit: int = 50,
    db=Depends(get_db)
):
    """
    List all analyses with pagination metadata
    """
    try:
        analysis_service = AnalysisService(db)
        analyses = await analysis_service.list_analyses(skip, limit)
        total_count = await analysis_service.get_analyses_count()
        
        return {
            "analyses": analyses,
            "total_count": total_count,
            "page": (skip // limit) + 1,
            "per_page": limit,
            "total_pages": (total_count + limit - 1) // limit,
            "has_next": (skip + limit) < total_count,
            "has_prev": skip > 0
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error listing analyses")
        raise HTTPException(status_code=500, detail=f"Failed to list analyses: {str(e)}")


@router.get("/analyses/{analysis_id}/from-pinecone")
async def get_analysis_from_pinecone(analysis_id: str):
    """
    Return full analysis from Pinecone if stored (analysis_payload_gz).
    For analyses saved after this feature, includes summary, components, threats, findings, gap_analysis, etc.
    """
    try:
        vector_service = VectorService()
        if not vector_service.enabled or not vector_service.index:
            raise HTTPException(status_code=503, detail="Pinecone not available")
        # Pinecone client is sync; run in a thread to avoid blocking the event loop
        analysis = await asyncio.to_thread(vector_service.get_analysis_from_pinecone, analysis_id)
        if analysis is None:
            raise HTTPException(status_code=404, detail="Analysis not found in Pinecone or no payload stored")
        return analysis
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to get analysis from Pinecone")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/analyses/{analysis_id}/findings-from-pinecone")
async def get_analysis_findings_from_pinecone(
    analysis_id: str,
    limit: int = Query(500, le=1000),
):
    """
    Return all findings for an analysis from Pinecone (for external processes).
    Each item is the stored metadata: analysis_id, document_id, finding_id, title, description, severity, priority, recommendation, component, source_type.
    """
    try:
        vector_service = VectorService()
        if not vector_service.enabled or not vector_service.index:
            raise HTTPException(status_code=503, detail="Pinecone not available")
        findings = await vector_service.get_analysis_findings_from_pinecone(analysis_id, limit=limit)
        return {"analysis_id": analysis_id, "findings": findings, "count": len(findings)}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to get findings from Pinecone")
        raise HTTPException(status_code=500, detail=str(e))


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
