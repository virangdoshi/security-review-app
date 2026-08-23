"""
Shared auto-analysis service to eliminate code duplication
"""
import asyncio
import uuid
from datetime import datetime
from typing import Any, Dict

from app.logging_config import get_request_aware_logger
from app.models import AnalysisResponse
from app.services.analysis_runner import run_analysis_background
from app.services.analysis_service import AnalysisService
from sqlalchemy.orm import Session

logger = get_request_aware_logger(__name__)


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
                from app.services.document_service import DocumentService

                doc_service = DocumentService(db_session)
                max_wait = 10
                wait_interval = 1
                waited = 0

                logger.info(
                    f"Verifying document {document_id} is available in Pinecone before starting analysis"
                )

                while waited < max_wait:
                    content = await doc_service.get_document_content(document_id)
                    if content and content.strip():
                        logger.info(
                            f"Document {document_id} is available in Pinecone after {waited}s"
                        )
                        break
                    logger.debug(
                        f"Document {document_id} not yet available in Pinecone, waiting {wait_interval}s..."
                    )
                    await asyncio.sleep(wait_interval)
                    waited += wait_interval

                if waited >= max_wait:
                    logger.warning(
                        f"Document {document_id} not available in Pinecone after {max_wait}s, proceeding anyway"
                    )

            except Exception as verify_error:
                logger.warning(
                    f"Failed to verify document availability for {document_id}: {verify_error}"
                )

            try:
                normalized_analysis_type = (
                    "security" if analysis_type == "security_review" else analysis_type
                )

                asyncio.create_task(
                    run_analysis_background(
                        analysis_id,
                        document_id,
                        normalized_analysis_type,
                        {},
                        user_id,
                    )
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
                    asyncio.create_task(
                        _monitor_analysis_timeout(analysis_id, analysis_timeout)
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
