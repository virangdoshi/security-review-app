"""
Shared auto-analysis service to eliminate code duplication
"""
import uuid
from datetime import datetime
from typing import Any, Dict

from app.logging_config import get_request_aware_logger
from app.models import AnalysisResponse
from app.services.analysis_runner import run_analysis_background
from app.services.analysis_service import AnalysisService
from app.services.task_queue import enqueue
from sqlalchemy.orm import Session

logger = get_request_aware_logger(__name__)


async def _wait_for_document_then_analyze(
    analysis_id: str,
    document_id: str,
    analysis_type: str,
    user_id: str,
    max_wait: int = 10,
) -> None:
    """Background readiness wait — does not hold the upload request DB session."""
    import asyncio

    try:
        from app.services.vector_service import VectorService

        vs = VectorService()
        waited = 0
        while waited < max_wait:
            if vs.enabled:
                doc = await vs.get_document_by_id(
                    document_id, namespace="documents", max_retries=1, retry_delay=0.05
                )
                if doc and (doc.get("content") or "").strip():
                    logger.info(
                        "Document %s available in Pinecone after %ss",
                        document_id,
                        waited,
                    )
                    break
            await asyncio.sleep(1)
            waited += 1
        if waited >= max_wait:
            logger.warning(
                "Document %s not confirmed in Pinecone after %ss; starting analysis anyway",
                document_id,
                max_wait,
            )
    except Exception as verify_error:
        logger.warning(
            "Document readiness check failed for %s: %s", document_id, verify_error
        )

    await run_analysis_background(
        analysis_id, document_id, analysis_type, {}, user_id
    )


class AutoAnalysisService:
    """Shared service for auto-analysis functionality"""

    @staticmethod
    async def start_auto_analysis(
        document_id: str,
        document_title: str,
        db_session: Session,
        analysis_type: str = "security_review",
        user_id: str = "",
    ) -> Dict[str, Any]:
        """
        Start auto-analysis for a document using proper async background tasks.

        user_id must be the authenticated user's id (required for tenancy).
        """
        if not user_id or user_id == "default":
            logger.error(
                "Refusing auto-analysis without real user_id",
                {"document_id": document_id},
            )
            return {
                "started": False,
                "error": "user_id required",
                "message": "Authenticated user required to start analysis",
            }

        try:
            analysis_service = AnalysisService(db_session, user_id=user_id)
            analysis_id = str(uuid.uuid4())

            placeholder = AnalysisResponse(
                analysis_id=analysis_id,
                document_id=document_id,
                document_title=document_title,
                timestamp=datetime.utcnow(),
                status="pending",
                components=[],
                threats=[],
                findings=[],
                detailed_risks=[],
                gap_analysis={
                    "missing_information": [],
                    "unclear_requirements": [],
                    "security_gaps": [],
                },
                summary={
                    "executive_summary": "Analysis started...",
                    "key_findings": [],
                    "risk_overview": {
                        "critical_count": 0,
                        "high_count": 0,
                        "medium_count": 0,
                        "low_count": 0,
                        "overall_risk_level": "low",
                    },
                    "compliance_status": {
                        "compliant_areas": [],
                        "non_compliant_areas": [],
                        "overall_status": "non_compliant",
                    },
                },
                confidence_score=0.0,
                analysis_metadata={
                    "analysis_version": "2.1.0",
                    "frameworks_used": [],
                    "analysis_duration": 0,
                    "reviewer_confidence": "Low",
                },
                raw_llm_output="Analysis started...",
            )

            await analysis_service._save_analysis(placeholder)

            try:
                normalized_analysis_type = (
                    "security" if analysis_type == "security_review" else analysis_type
                )

                # Bind via defaults so closures stay correct.
                enqueue(
                    lambda aid=analysis_id, did=document_id, atype=normalized_analysis_type, uid=user_id: _wait_for_document_then_analyze(
                        aid, did, atype, uid
                    ),
                    name=f"analysis:{analysis_id}",
                )

                # Mirror /analyze watchdog so auto-started reviews don't hang forever
                # if the worker dies (reload) or the LLM never returns.
                try:
                    from app.config import get_settings
                    from app.database import UserSettingsTable
                    from app.routers.analysis import _monitor_analysis_timeout

                    analysis_timeout = 900
                    provider_row = (
                        db_session.query(UserSettingsTable)
                        .filter(
                            UserSettingsTable.user_id == user_id,
                            UserSettingsTable.setting_key == "llm_provider",
                        )
                        .first()
                    )
                    if (
                        provider_row
                        and (provider_row.setting_value or "").strip().lower()
                        == "local"
                    ):
                        analysis_timeout = max(
                            900,
                            int(get_settings().local_llm_timeout_seconds or 900) + 120,
                        )
                    enqueue(
                        lambda aid=analysis_id, timeout=analysis_timeout: _monitor_analysis_timeout(
                            aid, timeout
                        ),
                        name=f"analysis-timeout:{analysis_id}",
                    )
                except Exception as mon_err:
                    logger.warning(
                        "Failed to schedule auto-analysis timeout monitor: %s",
                        mon_err,
                    )

                logger.info(f"Background analysis scheduled for: {document_id}")

                return {
                    "started": True,
                    "analysis_id": analysis_id,
                    "status": "started",
                    "message": "Security review started automatically",
                }

            except Exception as bg_error:
                logger.error(
                    f"Failed to schedule background analysis for {document_id}: {bg_error}"
                )

                try:
                    from app.database import AnalysisTable

                    db_analysis = (
                        db_session.query(AnalysisTable)
                        .filter(AnalysisTable.id == analysis_id)
                        .first()
                    )
                    if db_analysis:
                        db_analysis.status = "failed"
                        meta = (
                            db_analysis.analysis_metadata
                            if isinstance(db_analysis.analysis_metadata, dict)
                            else {}
                        )
                        meta["error_details"] = str(bg_error)
                        db_analysis.analysis_metadata = meta
                        db_session.commit()
                except Exception as update_error:
                    logger.error(f"Failed to update analysis status: {update_error}")
                    db_session.rollback()

                return {
                    "started": False,
                    "error": str(bg_error),
                    "message": "Document processed but analysis failed to start",
                }

        except Exception as e:
            logger.error(f"Failed to start auto-analysis for document {document_id}: {e}")
            return {
                "started": False,
                "error": str(e),
                "message": "Failed to start analysis",
            }
