"""Background analysis runner — imported by routers and auto_analysis (no router imports)."""
from __future__ import annotations

import traceback
import uuid
from datetime import datetime

from sqlalchemy import text

from app.database import SessionLocal
from app.logging_config import get_request_aware_logger
from app.services.analysis_service import AnalysisService

logger = get_request_aware_logger(__name__)


async def run_analysis_background(
    analysis_id: str,
    document_id: str,
    analysis_type: str,
    options: dict,
    user_id: str,
) -> None:
    """Background task with proper resource management and detailed logging."""
    import sys

    bg_logger = get_request_aware_logger(__name__ + ".background")

    bg_logger.info(
        "=== STARTING BACKGROUND ANALYSIS TASK ===",
        {
            "analysis_id": analysis_id,
            "document_id": document_id,
            "analysis_type": analysis_type,
            "user_id": user_id,
            "options_keys": list(options.keys()) if options else [],
            "python_version": sys.version,
            "task_started": datetime.utcnow().isoformat(),
        },
    )

    db = SessionLocal()
    try:
        bg_logger.debug("Testing database connection", {"analysis_id": analysis_id})
        db.execute(text("SELECT 1"))
        bg_logger.info("Database connection successful", {"analysis_id": analysis_id})

        service = AnalysisService(db, user_id=user_id)
        bg_logger.info(
            "Using AnalysisService (one-shot optimization enabled)",
            {
                "analysis_id": analysis_id,
                "service_class": service.__class__.__name__,
            },
        )

        try:
            from app.database import AnalysisTable

            analysis_record = (
                db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            )
            if analysis_record:
                analysis_record.status = "processing"
                analysis_record.started_at = datetime.utcnow()
                db.commit()
                bg_logger.info(
                    "Analysis status updated to processing",
                    {"analysis_id": analysis_id, "record_found": True},
                )
            else:
                bg_logger.warning(
                    "Analysis record not found for status update",
                    {"analysis_id": analysis_id},
                )
        except Exception as status_err:
            bg_logger.error(
                "Failed to update analysis status",
                {
                    "analysis_id": analysis_id,
                    "error": str(status_err),
                    "error_type": type(status_err).__name__,
                },
            )

        result = await service.perform_analysis(
            analysis_id, document_id, analysis_type, options
        )

        bg_logger.info(
            "=== BACKGROUND ANALYSIS COMPLETED SUCCESSFULLY ===",
            {
                "analysis_id": analysis_id,
                "document_id": document_id,
                "findings_count": len(result.findings) if result else 0,
                "components_count": len(result.components) if result else 0,
                "confidence_score": result.confidence_score if result else 0.0,
                "completed_at": datetime.utcnow().isoformat(),
            },
        )

    except Exception as e:
        bg_logger.error(
            "=== BACKGROUND ANALYSIS FAILED ===",
            {
                "analysis_id": analysis_id,
                "document_id": document_id,
                "error": str(e)[:200] + "..." if len(str(e)) > 200 else str(e),
                "error_type": type(e).__name__,
                "stack_trace": traceback.format_exc(),
                "failed_at": datetime.utcnow().isoformat(),
            },
        )

        try:
            from app.database import AnalysisTable
            from app.models import Finding

            analysis_record = (
                db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            )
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
                meta = (
                    analysis_record.analysis_metadata
                    if isinstance(analysis_record.analysis_metadata, dict)
                    else {}
                )
                meta["error_details"] = str(e)[:500] + (
                    "..." if len(str(e)) > 500 else ""
                )
                meta["error_type"] = type(e).__name__
                meta["failed_at"] = datetime.utcnow().isoformat()
                analysis_record.analysis_metadata = meta

                error_finding = Finding(
                    id=str(uuid.uuid4()),
                    title="Analysis Failed",
                    description=str(e)[:500] + "..." if len(str(e)) > 500 else str(e),
                    severity="medium",
                    priority="P2",
                    source_type="internal_mandatory",
                    recommendation="Please check the logs for more details and try again.",
                )
                analysis_record.findings = [error_finding.model_dump()]
                db.commit()

                bg_logger.info(
                    "Analysis status updated to failed",
                    {
                        "analysis_id": analysis_id,
                        "old_status": old_status,
                        "new_status": "failed",
                        "error_recorded": str(e)[:200] + "..."
                        if len(str(e)) > 200
                        else str(e),
                    },
                )
            else:
                bg_logger.warning(
                    "Analysis record not found for status update",
                    {"analysis_id": analysis_id},
                )

        except Exception as commit_error:
            bg_logger.error(
                "Failed to update analysis status",
                {
                    "analysis_id": analysis_id,
                    "commit_error": str(commit_error),
                    "commit_error_type": type(commit_error).__name__,
                    "original_error": str(e),
                    "stack_trace": traceback.format_exc(),
                },
            )
            db.rollback()

    finally:
        try:
            db.close()
            bg_logger.debug("Database session closed", {"analysis_id": analysis_id})
        except Exception as close_err:
            bg_logger.error(
                "Failed to close database session",
                {"analysis_id": analysis_id, "close_error": str(close_err)},
            )


# Back-compat alias used by older imports
_run_analysis_background = run_analysis_background
