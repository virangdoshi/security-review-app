import asyncio
import traceback
import uuid
import os
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.database import SessionLocal, UserSettingsTable, get_db
from app.logging_config import get_request_aware_logger
from app.models import AnalysisRequest, AnalysisResponse, User
from app.routers.auth import get_current_user, require_superuser
from app.rate_limit import limiter
from app.services.analysis_runner import run_analysis_background
from app.services.analysis_service import AnalysisService
from app.services.document_service import DocumentService
from app.services.vector_service import VectorService
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from sqlalchemy import text

router = APIRouter()
logger = get_request_aware_logger(__name__)

_IN_FLIGHT_STATUSES = ("pending", "processing")


def _user_id(current_user: User) -> str:
    return str(current_user.id)


def _naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Normalize aware/naive datetimes so subtraction never TypeErrors."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _assert_analysis_access(record, current_user: User) -> None:
    """Raise 404 if missing or not owned (superusers may access any).

    Legacy rows with a null ``user_id`` are only visible to superusers so
    authenticated tenants cannot read unscoped analyses by id.
    """
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    if getattr(current_user, "is_superuser", False):
        return
    owner = getattr(record, "user_id", None)
    if not owner or owner != str(current_user.id):
        raise HTTPException(status_code=404, detail="Analysis not found")


def _mark_analysis_failed_if_in_flight(
    db,
    analysis_id: str,
    *,
    summary: dict,
    findings: list,
    metadata_updates: dict,
    duration_seconds: Optional[float] = None,
    confidence_score: float = 0.0,
) -> bool:
    """Atomically fail an analysis only if it is still pending/processing.

    Returns True when a row was updated. Prevents timeout/stuck monitors from
    overwriting a concurrent ``completed`` (or already ``failed``) commit.
    """
    from app.database import AnalysisTable

    analysis_record = (
        db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
    )
    if analysis_record is None:
        return False
    if (analysis_record.status or "").lower() not in _IN_FLIGHT_STATUSES:
        return False

    now = datetime.utcnow()
    meta = (
        analysis_record.analysis_metadata
        if isinstance(analysis_record.analysis_metadata, dict)
        else {}
    )
    meta.update(metadata_updates)
    meta.setdefault("failed_at", now.isoformat())

    rows = (
        db.query(AnalysisTable)
        .filter(
            AnalysisTable.id == analysis_id,
            AnalysisTable.status.in_(list(_IN_FLIGHT_STATUSES)),
        )
        .update(
            {
                "status": "failed",
                "completed_at": now,
                "confidence_score": confidence_score,
                "summary": summary,
                "analysis_metadata": meta,
                "findings": findings,
                **(
                    {"duration_seconds": duration_seconds}
                    if duration_seconds is not None
                    else {}
                ),
            },
            synchronize_session=False,
        )
    )
    db.commit()
    return rows > 0


async def _monitor_analysis_timeout(analysis_id: str, timeout_seconds: int):
    """Monitor analysis and mark as failed if it times out"""
    bg_logger = get_request_aware_logger(__name__ + ".timeout_monitor")
    
    bg_logger.info("Starting analysis timeout monitoring", {
        "analysis_id": analysis_id,
        "timeout_seconds": timeout_seconds
    })
    
    # Wait for the timeout period
    await asyncio.sleep(timeout_seconds)
    
    # Conditionally fail only if still in-flight (compare-and-swap)
    db = SessionLocal()
    try:
        from app.database import AnalysisTable

        analysis_record = (
            db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
        )
        current_status = analysis_record.status if analysis_record else "not_found"
        if not analysis_record or (current_status or "").lower() not in _IN_FLIGHT_STATUSES:
            bg_logger.info("Analysis completed before timeout, no action needed", {
                "analysis_id": analysis_id,
                "current_status": current_status,
            })
            return

        updated = _mark_analysis_failed_if_in_flight(
            db,
            analysis_id,
            summary={
                "executive_summary": (
                    f"Analysis failed due to timeout after {timeout_seconds} seconds."
                ),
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
            },
            findings=[{
                "error": f"Analysis timed out after {timeout_seconds} seconds",
                "type": "timeout_error",
                "timestamp": datetime.utcnow().isoformat(),
            }],
            metadata_updates={
                "error_details": f"Analysis timed out after {timeout_seconds} seconds",
                "error_type": "timeout_error",
            },
            duration_seconds=float(timeout_seconds),
        )
        if updated:
            bg_logger.warning("Analysis marked as failed due to timeout", {
                "analysis_id": analysis_id,
                "old_status": current_status,
                "new_status": "failed",
                "timeout_seconds": timeout_seconds,
                "failed_at": datetime.utcnow().isoformat(),
            })
        else:
            bg_logger.info("Analysis completed before timeout, no action needed", {
                "analysis_id": analysis_id,
                "current_status": current_status,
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


async def _fail_in_flight_analyses_after_restart():
    """Mark pending/processing analyses failed after a local process restart.

    BackgroundTasks / asyncio tasks do not survive uvicorn --reload. Leaving
    them as processing makes the UI hang while Ollama goes idle.

    In production-like environments this global wipe is skipped: multi-worker
    / rolling restarts would otherwise fail live analyses on other workers.
    Stuck analyses there are handled by ``_mark_stuck_analyses_as_failed``.
    """
    bg_logger = get_request_aware_logger(__name__ + ".restart_cleanup")
    try:
        from app.config import is_production_like

        if is_production_like():
            bg_logger.info(
                "Skipping in-flight analysis wipe in production-like environment "
                "(multi-worker safe); stuck cleanup remains available"
            )
            return
    except Exception:
        bg_logger.exception("Could not resolve environment for restart cleanup")

    db = SessionLocal()
    try:
        from app.database import AnalysisTable

        in_flight = (
            db.query(AnalysisTable)
            .filter(AnalysisTable.status.in_(list(_IN_FLIGHT_STATUSES)))
            .all()
        )
        if not in_flight:
            bg_logger.info("No in-flight analyses to clear after restart")
            return

        now = datetime.utcnow()
        cleared = 0
        for analysis in in_flight:
            if _mark_analysis_failed_if_in_flight(
                db,
                analysis.id,
                summary={
                    "executive_summary": (
                        "Analysis was interrupted when the API process restarted "
                        "(e.g. uvicorn --reload). Re-run the review."
                    ),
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
                },
                findings=[
                    {
                        "title": "Analysis Failed",
                        "description": (
                            "Analysis was interrupted when the API process restarted "
                            "(e.g. uvicorn --reload). Re-run the review."
                        ),
                        "severity": "medium",
                        "priority": "P2",
                        "type": "process_restart",
                        "timestamp": now.isoformat(),
                    }
                ],
                metadata_updates={"error_type": "process_restart"},
            ):
                cleared += 1

        bg_logger.warning(
            "Marked in-flight analyses failed after process restart",
            {"count": cleared, "ids": [a.id for a in in_flight[:20]]},
        )
    except Exception as e:
        bg_logger.error(
            "Failed to clear in-flight analyses after restart",
            {"error": str(e), "error_type": type(e).__name__},
        )
        db.rollback()
    finally:
        db.close()


async def _mark_stuck_analyses_as_failed():
    """Mark analyses that have been stuck too long as failed"""
    bg_logger = get_request_aware_logger(__name__ + ".stuck_analysis_monitor")
    
    bg_logger.info("Starting stuck analysis cleanup")
    
    db = SessionLocal()
    try:
        from app.database import AnalysisTable
        
        # Find analyses stuck in pending/processing for more than 20 minutes
        # (local Ollama hybrid reviews commonly exceed 10 minutes).
        cutoff_time = datetime.utcnow() - timedelta(minutes=20)
        
        stuck_analyses = db.query(AnalysisTable).filter(
            AnalysisTable.status.in_(list(_IN_FLIGHT_STATUSES)),
            AnalysisTable.timestamp < cutoff_time
        ).all()
        
        bg_logger.info(f"Found {len(stuck_analyses)} stuck analyses", {
            "cutoff_time": cutoff_time.isoformat(),
            "stuck_count": len(stuck_analyses)
        })
        
        cleared = 0
        for analysis in stuck_analyses:
            old_status = analysis.status
            started = _naive_utc(analysis.timestamp) or datetime.utcnow()
            stuck_minutes = (datetime.utcnow() - started).total_seconds() / 60
            if _mark_analysis_failed_if_in_flight(
                db,
                analysis.id,
                summary={
                    "executive_summary": (
                        "Analysis was stuck and marked as failed by cleanup process"
                    ),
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
                },
                findings=[{
                    "error": "Analysis was stuck and marked as failed by cleanup process",
                    "type": "stuck_analysis_error",
                    "timestamp": datetime.utcnow().isoformat(),
                    "original_status": old_status,
                    "stuck_duration_minutes": stuck_minutes,
                }],
                metadata_updates={"error_type": "stuck_analysis_error"},
                duration_seconds=(datetime.utcnow() - started).total_seconds(),
            ):
                cleared += 1
                bg_logger.warning("Marked stuck analysis as failed", {
                    "analysis_id": analysis.id,
                    "old_status": old_status,
                    "new_status": "failed",
                    "stuck_duration_minutes": stuck_minutes,
                })
        
        if cleared:
            bg_logger.info(f"Successfully marked {cleared} stuck analyses as failed")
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
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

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
        
        # Verify document exists and caller owns it
        logger.debug("Verifying document exists", {
            "document_id": analysis_request.document_id
        })

        from app.document_access import assert_document_access

        assert_document_access(
            db,
            analysis_request.document_id,
            user_id=_user_id(current_user),
            is_superuser=bool(getattr(current_user, "is_superuser", False)),
        )
        
        doc_service = DocumentService(db, user_id=_user_id(current_user))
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
        
        uid = _user_id(current_user)
        logger.debug("Creating AnalysisService (with one-shot optimization)", {
            "user_id": uid
        })
        
        analysis_service = AnalysisService(db, user_id=uid)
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
            "task_function": "run_analysis_background"
        })
        
        try:
            background_tasks.add_task(
                run_analysis_background,
                analysis_id,
                analysis_request.document_id,
                normalized_analysis_type,
                analysis_request.options or {},
                uid,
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
        
        # Wall-clock watchdog. Local/Ollama hybrid reviews often exceed 5 minutes.
        from app.config import get_settings

        analysis_timeout = 900
        try:
            provider = (
                db.query(UserSettingsTable)
                .filter(
                    UserSettingsTable.user_id == _user_id(current_user),
                    UserSettingsTable.setting_key == "llm_provider",
                )
                .first()
            )
            if provider and (provider.setting_value or "").strip().lower() == "local":
                analysis_timeout = max(
                    900, int(get_settings().local_llm_timeout_seconds or 900) + 120
                )
        except Exception:
            analysis_timeout = 900

        logger.info("Setting up analysis timeout monitoring", {
            "analysis_id": analysis_id,
            "timeout_seconds": analysis_timeout,
        })

        background_tasks.add_task(
            _monitor_analysis_timeout,
            analysis_id,
            analysis_timeout,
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
        # Do not return HTTP 200 with a pending placeholder — clients would poll a
        # run that was never successfully scheduled and show a false "complete".
        raise HTTPException(
            status_code=500,
            detail=f"Failed to start analysis: {str(e)}",
        )


@router.post("/cleanup-stuck-analyses")
async def cleanup_stuck_analyses(
    current_user: User = Depends(require_superuser),
):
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
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Get the result of a document analysis
    """
    logger.info("=== GET ANALYSIS RESULT REQUEST ===", {
        "analysis_id": analysis_id,
        "request_time": datetime.utcnow().isoformat()
    })
    
    try:
        analysis_service = AnalysisService(db, user_id=_user_id(current_user))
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
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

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
                AnalysisTable.user_id,
            )
            .filter(AnalysisTable.id == analysis_id)
            .first()
        )
        if not record:
            logger.warning("Analysis not found for status check", {"analysis_id": analysis_id})
            raise HTTPException(status_code=404, detail="Analysis not found")
        _assert_analysis_access(record, current_user)

        db_status = (record.status or "unknown").lower()
        confidence_score = float(record.confidence_score or 0.0)
        now = datetime.utcnow()
        started_at = _naive_utc(record.started_at or record.timestamp)
        completed_at = _naive_utc(record.completed_at)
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
        elif final_status == "processing":
            if db_status == "pending":
                message = "Queued — waiting to start"
            else:
                message = "Running security review pipeline"

        # Soft progress for the UI (no fine-grained stage telemetry yet).
        if final_status in ("completed", "failed"):
            progress = 100
        elif db_status == "pending":
            progress = 5
        elif elapsed_seconds is not None:
            # Climb toward 90% over ~3 minutes while still running.
            progress = min(90, int(10 + (elapsed_seconds / 180.0) * 80))
        else:
            progress = 15

        return {
            "analysis_id": analysis_id,
            "status": final_status,
            "progress": progress,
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
    current_user: User = Depends(get_current_user),

):
    """Search analyses by semantic similarity (Pinecone index). Returns full analyses from SQL."""
    try:
        vector_service = VectorService()
        if not vector_service.enabled:
            raise HTTPException(status_code=503, detail="Search service not available")
        hits = await vector_service.search_analyses(query=q, top_k=top_k)
        if not hits:
            return {"analyses": [], "total": 0}
        analysis_service = AnalysisService(db, user_id=_user_id(current_user))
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
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    List all analyses with pagination metadata
    """
    try:
        analysis_service = AnalysisService(db, user_id=_user_id(current_user))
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
async def get_analysis_from_pinecone(
    analysis_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return full analysis from Pinecone if stored (analysis_payload_gz).
    For analyses saved after this feature, includes summary, components, threats, findings, gap_analysis, etc.
    """
    try:
        from app.database import AnalysisTable

        # Enforce SQL ownership before returning vector payload (prevents IDOR by id).
        record = db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
        _assert_analysis_access(record, current_user)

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
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return all findings for an analysis from Pinecone (for external processes).
    Each item is the stored metadata: analysis_id, document_id, finding_id, title, description, severity, priority, recommendation, component, source_type.
    """
    try:
        from app.database import AnalysisTable

        record = db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
        _assert_analysis_access(record, current_user)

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
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Delete an analysis
    """
    try:
        analysis_service = AnalysisService(db, user_id=_user_id(current_user))
        success = await analysis_service.delete_analysis(analysis_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Analysis not found")
            
        return {"message": "Analysis deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unhandled error deleting analysis")
        raise HTTPException(status_code=500, detail=f"Failed to delete analysis: {str(e)}")
