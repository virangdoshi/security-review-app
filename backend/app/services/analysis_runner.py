"""Background analysis runner — imported by routers and auto_analysis (no router imports)."""
from __future__ import annotations

import traceback
import uuid
from datetime import datetime, timezone

from sqlalchemy import text

from app.database import SessionLocal
from app.logging_config import get_request_aware_logger
from app.services.analysis_service import AnalysisService

logger = get_request_aware_logger(__name__)


def _utc_now() -> datetime:
    # Match AnalysisTable DateTime columns (naive UTC). Aware datetimes can
    # fail on SQLite/SA writes and break status-poll subtraction.
    return datetime.now(timezone.utc).replace(tzinfo=None)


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
        extra={
            "analysis_id": analysis_id,
            "document_id": document_id,
            "analysis_type": analysis_type,
            "user_id": user_id,
            "options_keys": list(options.keys()) if options else [],
            "python_version": sys.version,
            "task_started": _utc_now().isoformat(),
        },
    )

    db = SessionLocal()
    try:
        bg_logger.debug("Testing database connection", extra={"analysis_id": analysis_id})
        db.execute(text("SELECT 1"))
        bg_logger.info("Database connection successful", extra={"analysis_id": analysis_id})

        service = AnalysisService(db, user_id=user_id)
        bg_logger.info(
            "Using AnalysisService (one-shot optimization enabled)",
            extra={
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
                current = (analysis_record.status or "").lower()
                if current in {"completed", "failed"}:
                    bg_logger.warning(
                        "Refusing to set processing on terminal analysis",
                        extra={"analysis_id": analysis_id, "current_status": current},
                    )
                    return
                rows = (
                    db.query(AnalysisTable)
                    .filter(
                        AnalysisTable.id == analysis_id,
                        AnalysisTable.status.in_(["pending", "processing"]),
                    )
                    .update(
                        {
                            "status": "processing",
                            "started_at": _utc_now(),
                        },
                        synchronize_session=False,
                    )
                )
                db.commit()
                if not rows:
                    rec = (
                        db.query(AnalysisTable)
                        .filter(AnalysisTable.id == analysis_id)
                        .first()
                    )
                    st = (rec.status or "").lower() if rec else "missing"
                    bg_logger.warning(
                        "Lost race setting processing; aborting worker",
                        extra={"analysis_id": analysis_id, "current_status": st},
                    )
                    return
                bg_logger.info(
                    "Analysis status updated to processing",
                    extra={"analysis_id": analysis_id, "record_found": True},
                )
            else:
                bg_logger.warning(
                    "Analysis record not found for status update",
                    extra={"analysis_id": analysis_id},
                )
                return
        except Exception as status_err:  # noqa: BLE001 — best-effort status update
            bg_logger.error(
                "Failed to update analysis status",
                extra={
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
            extra={
                "analysis_id": analysis_id,
                "document_id": document_id,
                "findings_count": len(result.findings) if result else 0,
                "components_count": len(result.components) if result else 0,
                "confidence_score": result.confidence_score if result else 0.0,
                "completed_at": _utc_now().isoformat(),
            },
        )

    except Exception as e:  # noqa: BLE001 — surface any analysis failure to DB/status
        bg_logger.error(
            "=== BACKGROUND ANALYSIS FAILED ===",
            extra={
                "analysis_id": analysis_id,
                "document_id": document_id,
                "error": str(e)[:200] + "..." if len(str(e)) > 200 else str(e),
                "error_type": type(e).__name__,
                "stack_trace": traceback.format_exc(),
                "failed_at": _utc_now().isoformat(),
            },
        )

        try:
            from app.database import AnalysisTable
            from app.models import Finding

            analysis_record = (
                db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            )
            if analysis_record:
                current = (analysis_record.status or "").lower()
                if current in {"completed", "failed"}:
                    bg_logger.info(
                        "Skipping failure status write; analysis already terminal",
                        extra={
                            "analysis_id": analysis_id,
                            "current_status": current,
                        },
                    )
                else:
                    # Compare-and-swap: only fail if still in-flight
                    rows = (
                        db.query(AnalysisTable)
                        .filter(
                            AnalysisTable.id == analysis_id,
                            AnalysisTable.status.in_(["pending", "processing"]),
                        )
                        .update(
                            {
                                "status": "failed",
                                "completed_at": _utc_now(),
                                "confidence_score": 0.0,
                                "summary": {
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
                                },
                                "analysis_metadata": {
                                    **(
                                        analysis_record.analysis_metadata
                                        if isinstance(
                                            analysis_record.analysis_metadata, dict
                                        )
                                        else {}
                                    ),
                                    "error_details": str(e)[:500]
                                    + ("..." if len(str(e)) > 500 else ""),
                                    "error_type": type(e).__name__,
                                    "failed_at": _utc_now().isoformat(),
                                },
                                "findings": [
                                    Finding(
                                        id=str(uuid.uuid4()),
                                        title="Analysis Failed",
                                        description=str(e)[:500]
                                        + ("..." if len(str(e)) > 500 else ""),
                                        severity="medium",
                                        priority="P2",
                                        source_type="internal_mandatory",
                                        recommendation=(
                                            "Please check the logs for more details and try again."
                                        ),
                                    ).model_dump()
                                ],
                            },
                            synchronize_session=False,
                        )
                    )
                    db.commit()
                    if rows:
                        bg_logger.info(
                            "Analysis status updated to failed",
                            extra={
                                "analysis_id": analysis_id,
                                "old_status": current,
                                "new_status": "failed",
                                "error_recorded": str(e)[:200]
                                + ("..." if len(str(e)) > 200 else ""),
                            },
                        )
            else:
                bg_logger.warning(
                    "Analysis record not found for status update",
                    extra={"analysis_id": analysis_id},
                )

        except Exception as commit_error:  # noqa: BLE001 — never lose original failure
            bg_logger.error(
                "Failed to update analysis status",
                extra={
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
            bg_logger.debug(
                "Database session closed", extra={"analysis_id": analysis_id}
            )
        except Exception as close_err:  # noqa: BLE001 — close best-effort
            bg_logger.error(
                "Failed to close database session",
                extra={"analysis_id": analysis_id, "close_error": str(close_err)},
            )


# Back-compat alias used by older imports
_run_analysis_background = run_analysis_background
