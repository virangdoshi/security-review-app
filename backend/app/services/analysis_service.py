import asyncio
import base64
import gzip
import json
import os
import re
import traceback
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import AnalysisTable, UserSettingsTable
from app.logging_config import get_request_aware_logger, log_performance
from app.models import (AnalysisResponse, Component, DetailedRisk, Finding,
                        GapAnalysis, Priority, SourceType, Threat)
from app.services.api_key_service import ApiKeyService
from app.services.custom_knowledge_service import CustomKnowledgeService
from app.services.document_service import DocumentService
from app.services.knowledge_integrations import (IntegrationsManager,
                                                 KnowledgeDocument)
from app.services.knowledge_service import KnowledgeService
from app.services.llm_service import LLMService
from app.services.pii_service import PIIService
from app.services.threat_model_mapper import ThreatModelMapper
from app.services.threat_modeling_service import ThreatModelingService
from app.services.vector_service import VectorService
from app.services.comprehensive_security_analyzer import ComprehensiveSecurityAnalyzer
from app.services.optimized_security_analyzer import OptimizedSecurityAnalyzer
from app.services.hybrid_security_analyzer import HybridSecurityAnalyzer
from app.services.component_extractor import extract_components_comprehensive
from app.services.review import (
    chunk_document,
    run_review_post_processing,
)
from sqlalchemy import text
from sqlalchemy.orm import Session

logger = get_request_aware_logger(__name__)

class AnalysisService:
    """Analysis service with enhanced lifecycle logging"""
    
    def __init__(self, db: Session, user_id: str = "default"):
        self.db = db
        self.user_id = user_id
        self._created_at = datetime.utcnow()
        self._instance_id = id(self)
        
        logger.info("AnalysisService initialization started", {
            'instance_id': self._instance_id,
            'user_id': user_id,
            'db_session_id': id(db) if db else None
        })
        
        # DocumentService needs Pinecone; keep analysis reads/deletes usable without it.
        try:
            self.document_service = DocumentService(db)
            logger.debug("DocumentService initialized in AnalysisService", {
                'instance_id': self._instance_id
            })
        except Exception as e:
            logger.warning("DocumentService unavailable, continuing without vector-backed docs", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            self.document_service = None
        
        try:
            self.knowledge_service = KnowledgeService(db)
            logger.debug("KnowledgeService initialized in AnalysisService", {
                'instance_id': self._instance_id
            })
        except Exception as e:
            logger.error("Failed to initialize KnowledgeService", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            raise
        
        try:
            self.integrations_manager = IntegrationsManager()
            logger.debug("IntegrationsManager initialized in AnalysisService", {
                'instance_id': self._instance_id
            })
        except Exception as e:
            logger.error("Failed to initialize IntegrationsManager", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            raise
        
        # Store logger reference to avoid scoping issues
        self._logger = logger

        self._llm_initialized = False
        try:
            self.llm_service = LLMService()
            self._llm_initialized = True
            logger.debug("LLMService initialized in AnalysisService", {
                'instance_id': self._instance_id
            })
        except Exception as e:
            logger.error("Failed to initialize LLMService", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            self.llm_service = None

        try:
            self.pii_service = PIIService()
            logger.debug("PIIService initialized in AnalysisService", {
                'instance_id': self._instance_id
            })
        except Exception as e:
            logger.error("Failed to initialize PIIService", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            self.pii_service = None
        
        try:
            if self.llm_service:
                self.threat_modeling_service = ThreatModelingService(self.llm_service)
                logger.debug("ThreatModelingService initialized in AnalysisService", {
                    'instance_id': self._instance_id
                })
            else:
                self.threat_modeling_service = None
                logger.warning("ThreatModelingService skipped - no LLM service", {
                    'instance_id': self._instance_id
                })
        except Exception as e:
            logger.error("Failed to initialize ThreatModelingService", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            self.threat_modeling_service = None

        try:
            self.custom_knowledge_service = CustomKnowledgeService()
            logger.debug("CustomKnowledgeService initialized in AnalysisService", {
                'instance_id': self._instance_id
            })
        except Exception as e:
            logger.error("Failed to initialize CustomKnowledgeService", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            self.custom_knowledge_service = None

        # Vector service is optional (Pinecone may not be configured in local/dev).
        # Avoid failing analysis initialization if Pinecone/OpenAI embeddings are unavailable.
        self.vector_service = None
        try:
            if os.getenv("PINECONE_API_KEY"):
                # Pass LLMService to VectorService for embeddings
                self.vector_service = VectorService(llm_service=self.llm_service)
                logger.debug("VectorService initialized in AnalysisService", {
                    'instance_id': self._instance_id,
                    'image_processor_available': getattr(self.vector_service, 'image_processor_available', False),
                    'embedding_provider': self.llm_service.default_provider if self.llm_service else 'none'
                })
        except Exception as e:
            logger.warning("Vector service unavailable, continuing without vector search", {
                'instance_id': self._instance_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
        
        # Initialize image analysis capabilities
        self.image_analysis_enabled = False
        if self.vector_service and hasattr(self.vector_service, 'image_processor_available'):
            self.image_analysis_enabled = self.vector_service.image_processor_available
            logger.debug("Image analysis capability determined", {
                'instance_id': self._instance_id,
                'image_analysis_enabled': self.image_analysis_enabled
            })
        
        logger.info("AnalysisService initialization completed", {
            'instance_id': self._instance_id,
            'database_connected': True,
            'llm_service_initialized': self._llm_initialized,
            'threat_modeling_initialized': self.threat_modeling_service is not None,
            'custom_knowledge_initialized': self.custom_knowledge_service is not None,
            'vector_service_initialized': self.vector_service is not None,
            'image_analysis_enabled': self.image_analysis_enabled,
            'pii_service_initialized': self.pii_service is not None,
            'user_id': user_id,
            'initialization_time_seconds': (datetime.utcnow() - self._created_at).total_seconds()
        })
    
    def __del__(self):
        """Destructor for cleanup logging"""
        try:
            logger.debug("AnalysisService being destroyed", {
                'instance_id': getattr(self, '_instance_id', 'unknown'),
                'age_seconds': (datetime.utcnow() - getattr(self, '_created_at', datetime.utcnow())).total_seconds(),
                'active_services_count': len(_active_analysis_services),
                'user_id': getattr(self, 'user_id', 'unknown')
            })
        except:
            pass  # Ignore errors during cleanup

    @staticmethod
    def _looks_like_non_document_content(content: str) -> bool:
        """Detect auth/error placeholders that should not be analyzed."""
        text = (content or "").strip().lower()
        if not text:
            return True

        auth_markers = (
            "log in with atlassian",
            "login with atlassian",
            "atlassian account",
            "sign in",
            "log in",
            "javascript is disabled",
            "javascript load error",
            "id-frontend.prod",
            "continue with google",
            "continue with microsoft",
            "forgot your password",
            "two-step verification",
        )
        if any(m in text for m in auth_markers):
            return True

        if len(text) < 500:
            # Extremely short inputs are usually placeholders for this flow.
            return True
        return False
    
    async def _ensure_llm_service(self):
        if self._llm_initialized:
            return
        await self._init_llm_service()
        self._llm_initialized = True

    async def _init_llm_service(self):
        """Initialize LLM service with user's API keys and local LLM settings"""
        try:
            from app.services.local_llm import (
                SETTING_API_KEY,
                SETTING_BASE_URL,
                SETTING_MODEL,
                resolve_local_llm_config,
            )

            # Get user's API keys
            openai_key = await ApiKeyService.get_latest_api_key(self.user_id, "openai")
            anthropic_key = await ApiKeyService.get_latest_api_key(self.user_id, "anthropic")
            gemini_key = await ApiKeyService.get_latest_api_key(self.user_id, "gemini")

            local_base = None
            local_model = None
            local_api_key = None
            try:
                def _sv(key: str):
                    row = self.db.query(UserSettingsTable).filter(
                        UserSettingsTable.user_id == self.user_id,
                        UserSettingsTable.setting_key == key,
                    ).first()
                    return row.setting_value if row else None

                local_cfg = resolve_local_llm_config(
                    user_base_url=_sv(SETTING_BASE_URL),
                    user_model=_sv(SETTING_MODEL),
                    user_api_key=_sv(SETTING_API_KEY),
                )
                local_base = local_cfg["base_url"] or None
                local_model = local_cfg["model"] or None
                local_api_key = local_cfg["api_key"] or None
            except Exception as e:
                self._logger.debug(f"Could not load local LLM settings: {e}")
            
            # Initialize LLM service with user keys
            self.llm_service = LLMService(
                user_openai_key=openai_key,
                user_anthropic_key=anthropic_key,
                user_gemini_key=gemini_key,
                local_base_url=local_base,
                local_model=local_model,
                local_api_key=local_api_key,
            )
            
            logger.info(f"LLM service initialized for user {self.user_id}", {
                'has_openai_key': bool(openai_key),
                'has_anthropic_key': bool(anthropic_key),
                'has_gemini_key': bool(gemini_key),
                'local_configured': bool(self.llm_service.local_client),
                'default_provider': getattr(self.llm_service, 'default_provider', None)
            })
            
        except Exception as e:
            self._logger.error(f"Failed to initialize LLM service for user {self.user_id}: {e}")
            # Fall back to default initialization
            self.llm_service = LLMService()

    @log_performance("perform_analysis")
    async def perform_analysis(
        self,
        analysis_id: str,
        document_id: str,
        analysis_type: str,
        options: Dict[str, Any] = {}
    ) -> AnalysisResponse:
        """Perform comprehensive security analysis on a document (depth-focused)"""
        start_time = datetime.utcnow()
        step_start = start_time
        
        # Disable one-shot optimization for comprehensive analysis
        use_one_shot = os.getenv("USE_ONE_SHOT_OPTIMIZATION", "false").lower() == "true"
        
        self._logger.info("=== STARTING SECURITY ANALYSIS ===", {
            'analysis_id': analysis_id,
            'document_id': document_id,
            'analysis_type': analysis_type,
            'options': options,
            'started_at': start_time.isoformat(),
            'service_class': self.__class__.__name__,
            'use_one_shot_optimization': use_one_shot
        })

        trace_enabled = os.getenv("TRACE_SECURITY_REVIEW", "false").lower() == "true"
        if trace_enabled:
            self._logger.info("TRACE_SECURITY_REVIEW enabled", {
                'analysis_id': analysis_id,
                'document_id': document_id,
                'analysis_type': analysis_type
            })
        
        # Update analysis start time in database (CAS — do not regress terminal rows)
        try:
            rows = (
                self.db.query(AnalysisTable)
                .filter(
                    AnalysisTable.id == analysis_id,
                    AnalysisTable.status.in_(["pending", "processing"]),
                )
                .update(
                    {
                        "started_at": start_time,
                        "status": "processing",
                    },
                    synchronize_session=False,
                )
            )
            self.db.commit()
            if rows:
                self._logger.debug("Updated analysis start time and status", {
                    'analysis_id': analysis_id,
                    'started_at': start_time.isoformat(),
                    'status': 'processing'
                })
            else:
                self._logger.warning(
                    "Skipped processing status update; analysis not in-flight",
                    {"analysis_id": analysis_id},
                )
        except Exception as e:
            self._logger.warning("Failed to update analysis start time", {
                'analysis_id': analysis_id,
                'error': str(e)
            })
        
        # Fetch document metadata from Pinecone only (no SQL)
        if not self.document_service:
            raise RuntimeError(
                "DocumentService unavailable — configure Pinecone to run analyses"
            )
        try:
            doc = await self.document_service.get_document(document_id)
            if doc:
                document = type('Document', (), {
                    'filename': doc.filename,
                    'id': doc.id
                })()
                self._logger.debug("Retrieved document metadata from Pinecone", {
                    'document_id': document_id,
                    'filename': document.filename
                })
            else:
                document = type('Document', (), {
                    'filename': f'Document {document_id}',
                    'id': document_id
                })()
        except Exception as e:
            self._logger.error(f"Failed to get document from Pinecone: {e}", {
                'document_id': document_id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            document = type('Document', (), {
                'filename': f'Document {document_id}',
                'id': document_id
            })()
        
        try:
            self._logger.info("Initializing LLM service", {
                'analysis_id': analysis_id
            })
            
            await self._ensure_llm_service()

            # Apply provider from DB (user selection in UI) so analysis uses chosen LLM
            try:
                from app.services.local_llm import apply_user_llm_settings

                settings_user_id = self.user_id or "default"
                apply_user_llm_settings(self.llm_service, self.db, settings_user_id)
                self._logger.info("Using LLM provider from settings", {
                    'analysis_id': analysis_id,
                    'provider': getattr(self.llm_service, 'default_provider', None),
                    'user_id': settings_user_id,
                })
            except Exception as e:
                self._logger.warning("Could not read llm_provider from settings", {
                    'analysis_id': analysis_id,
                    'error': str(e)
                })

            self._logger.info("LLM service ready", {
                'analysis_id': analysis_id,
                'default_provider': getattr(self.llm_service, 'default_provider', None),
                'default_model': getattr(self.llm_service, 'default_model', None),
                'elapsed_ms': int((datetime.utcnow() - step_start).total_seconds() * 1000)
            })
            step_start = datetime.utcnow()
            
            if self.threat_modeling_service:
                self.threat_modeling_service.llm_service = self.llm_service

            # Get document content (tries SQL first, then Pinecone)
            self._logger.debug("Fetching document content", {'document_id': document_id})
            content = await self.document_service.get_document_content(document_id)
            
            if not content:
                error_msg = "Could not extract document content"
                self._logger.error(error_msg, {
                    'analysis_id': analysis_id,
                    'document_id': document_id
                })
                raise ValueError(error_msg)

            self._logger.info("Document content extracted successfully", {
                'analysis_id': analysis_id,
                'content_length': len(content),
                'content_preview': content[:200] + "..." if len(content) > 200 else content,
                'full_document_passed': True,
            })

            if self._looks_like_non_document_content(content):
                msg = (
                    "Fetched content appears to be an authentication/error page "
                    "(not the requested design document). Verify Confluence access/session."
                )
                self._logger.warning(
                    "Aborting analysis due to non-document content",
                    {
                        "analysis_id": analysis_id,
                        "document_id": document_id,
                        "content_preview": content[:260],
                    },
                )
                raise ValueError(msg)

            self._logger.info("Document content ready", {
                'analysis_id': analysis_id,
                'document_id': document_id,
                'content_length': len(content),
                'elapsed_ms': int((datetime.utcnow() - step_start).total_seconds() * 1000)
            })
            step_start = datetime.utcnow()
            
            if trace_enabled:
                self._logger.info("Document content fetched (trace)", {
                    'analysis_id': analysis_id,
                    'document_id': document_id,
                    'content_length': len(content),
                    'content_preview': (content[:800] + "...") if len(content) > 800 else content
                })
            
            # Perform comprehensive multi-stage security analysis
            self._logger.info("Performing comprehensive multi-stage security analysis", {
                'analysis_id': analysis_id,
                'content_length': len(content)
            })
            
            # Choose analysis approach based on environment
            analysis_approach = os.getenv("ANALYSIS_APPROACH", "hybrid").lower()

            self._logger.info("Analysis approach selected", {
                'analysis_id': analysis_id,
                'analysis_approach': analysis_approach
            })
            
            if analysis_approach == "hybrid":
                # Stage 1: Extract components up-front so the analyzer can cite
                # them by name. This is cheap and gives the hybrid prompt
                # structural grounding. Components may also be re-extracted
                # inside the analyzer if the LLM surfaces more.
                self._logger.info("Stage 1 (hybrid): Extracting components for grounding")
                components = await extract_components_comprehensive(self.llm_service, content)
                self._logger.info(f"Hybrid: {len(components)} components extracted")

                # Retrieval: pull org-KB context when enabled. Gated by env
                # so existing deployments don't pay the latency / vendor
                # dependency until they opt in.
                grounding_enabled = os.getenv(
                    "SECURITY_REVIEW_GROUND_WITH_KB", "true"
                ).strip().lower() in ("1", "true", "yes", "on")
                context_chunks: Optional[List[Dict[str, Any]]] = None
                if grounding_enabled:
                    try:
                        context_chunks = await self._collect_minimal_context()
                        self._logger.info(
                            "Hybrid: retrieved context chunks",
                            {"context_chunk_count": len(context_chunks or [])},
                        )
                    except Exception as ctx_err:
                        self._logger.warning(
                            "Hybrid: context retrieval failed; continuing without it",
                            {"error": str(ctx_err)},
                        )
                        context_chunks = None

                # Stage 2: Run the canonical hybrid analyzer.
                self._logger.info("Stage 2 (hybrid): Running canonical hybrid security analyzer")
                hybrid_analyzer = HybridSecurityAnalyzer(self.llm_service)
                comprehensive_results = await hybrid_analyzer.perform_hybrid_analysis(
                    content,
                    self.user_id,
                    doc_id=document_id,
                    components=components,
                    context_chunks=context_chunks,
                )
                self._logger.info("Stage 2 (hybrid) completed", {
                    'analysis_id': analysis_id,
                    'elapsed_ms': int((datetime.utcnow() - step_start).total_seconds() * 1000)
                })
                step_start = datetime.utcnow()

                # Top up components from the analyzer response if it found more.
                analyzer_components = comprehensive_results.get(
                    "comprehensive_analysis", {}
                ).get("components", []) or []
                known_names = {c.name.lower() for c in components if getattr(c, "name", None)}
                for comp_data in analyzer_components:
                    name = (comp_data.get("name") or "").strip()
                    if not name or name.lower() in known_names:
                        continue
                    components.append(
                        Component(
                            id=comp_data.get("id", str(uuid.uuid4())),
                            name=name,
                            type=comp_data.get("type", "unknown"),
                            description=comp_data.get("description", ""),
                            trust_boundary=comp_data.get("trust_boundary", "internal"),
                            data_classification=comp_data.get("data_classification", "internal"),
                            related_features=None,
                            technologies=comp_data.get("technologies", []),
                        )
                    )
                    known_names.add(name.lower())
                self._logger.info(f"Hybrid analysis: {len(components)} components total")

                # Stage 3: Deterministic review pipeline post-processing.
                self._logger.info("Stage 3 (hybrid): Review pipeline post-processing")
                doc_chunks = chunk_document(content, doc_id=document_id)
                processed_findings, pipeline_metrics = await run_review_post_processing(
                    findings=comprehensive_results.get("all_findings", []),
                    components=components,
                    chunks=doc_chunks,
                    llm_service=self.llm_service,
                )
                comprehensive_results["all_findings"] = processed_findings
                # Keep comprehensive_analysis in sync so downstream code that
                # pulls from either key sees the processed output.
                comprehensive_analysis = comprehensive_results.setdefault(
                    "comprehensive_analysis", {}
                )
                comprehensive_analysis["owasp_findings"] = processed_findings
                comprehensive_analysis["llm_findings"] = [
                    f for f in processed_findings
                    if isinstance(f, dict) and f.get("ai_related") is True
                ]
                analyzer_metrics = comprehensive_results.setdefault("analysis_metrics", {})
                analyzer_metrics["pipeline"] = pipeline_metrics.as_dict()
                analyzer_metrics["findings_in"] = pipeline_metrics.findings_in
                analyzer_metrics["findings_out"] = pipeline_metrics.findings_out
                self._logger.info(
                    "Stage 3 (hybrid) completed",
                    {
                        "analysis_id": analysis_id,
                        "elapsed_ms": int((datetime.utcnow() - step_start).total_seconds() * 1000),
                        **pipeline_metrics.as_dict(),
                    },
                )
                step_start = datetime.utcnow()
            else:
                self._logger.warning(
                    "Non-canonical analysis approach selected; hybrid is the supported path",
                    {"analysis_approach": analysis_approach},
                )
                # Stage 1: Extract components using LLM-based analysis (for non-hybrid approaches)
                self._logger.info("Stage 1: Extracting system components")
                components = await extract_components_comprehensive(self.llm_service, content)
                self._logger.info(f"Extracted {len(components)} components")

                self._logger.info("Stage 1 completed", {
                    'analysis_id': analysis_id,
                    'components_count': len(components),
                    'elapsed_ms': int((datetime.utcnow() - step_start).total_seconds() * 1000)
                })
                step_start = datetime.utcnow()
                
                if analysis_approach == "optimized":
                    # Stage 2-3: Perform optimized security analysis (3 LLM calls)
                    self._logger.info("Stage 2-3: Running optimized security analysis (3 LLM calls)")
                    optimized_analyzer = OptimizedSecurityAnalyzer(self.llm_service)
                    comprehensive_results = await optimized_analyzer.perform_optimized_analysis(
                        components, content, self.user_id
                    )
                    self._logger.info("Stage 2-3 completed", {
                        'analysis_id': analysis_id,
                        'elapsed_ms': int((datetime.utcnow() - step_start).total_seconds() * 1000)
                    })
                    step_start = datetime.utcnow()
                else:
                    # Stage 2-7: Perform comprehensive security analysis (53+ LLM calls)
                    self._logger.info("Stage 2-7: Running comprehensive security analysis (53+ LLM calls)")
                    comprehensive_analyzer = ComprehensiveSecurityAnalyzer(self.llm_service)
                    comprehensive_results = await comprehensive_analyzer.perform_comprehensive_analysis(
                        components, content, self.user_id
                    )
                    self._logger.info("Stage 2-7 completed", {
                        'analysis_id': analysis_id,
                        'elapsed_ms': int((datetime.utcnow() - step_start).total_seconds() * 1000)
                    })
                    step_start = datetime.utcnow()
            
            # Extract findings and threats from comprehensive analysis
            if analysis_approach == "hybrid":
                # Hybrid approach has different structure
                comp_analysis = comprehensive_results.get('comprehensive_analysis', {})
                findings = list(comp_analysis.get('owasp_findings', []) or [])
                findings.extend(comp_analysis.get('llm_findings', []) or [])
                findings.extend(comp_analysis.get('vulnerabilities', []) or [])
                # Avoid double-counting when llm_findings is a subset of
                # owasp_findings (current hybrid analyzer behavior).
                deduped_findings = []
                seen_keys = set()
                for f in findings:
                    if isinstance(f, dict):
                        key = (
                            str(f.get("id") or "").strip().lower(),
                            str(f.get("title") or "").strip().lower(),
                            str(f.get("description") or "").strip().lower(),
                        )
                    else:
                        key = (
                            str(getattr(f, "id", "") or "").strip().lower(),
                            str(getattr(f, "title", "") or "").strip().lower(),
                            str(getattr(f, "description", "") or "").strip().lower(),
                        )
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    deduped_findings.append(f)
                findings = deduped_findings
                threats_data = comp_analysis.get('mitre_threats', [])
                
                # Add SAMM maturity gaps to compliance gaps
                samm_gaps = comp_analysis.get('samm_maturity_gaps', [])
                if samm_gaps:
                    # Convert SAMM gaps to findings format
                    for gap in samm_gaps:
                        samm_finding = {
                            "id": gap.get('id', f"samm-{len(findings)}"),
                            "title": f"SAMM Maturity Gap: {gap.get('title', 'Unknown')}",
                            "description": gap.get('description', ''),
                            "severity": "high" if gap.get('business_risk') == 'high' else "medium",
                            "priority": "P1" if gap.get('business_risk') == 'high' else "P2",
                            "affected_components": [],
                            "evidence": f"Current maturity: {gap.get('current_maturity', 0)}, Target: {gap.get('target_maturity', 3)}",
                            "recommendation": "; ".join(gap.get('improvement_actions', [])),
                            "owasp_category": "SAMM",
                            "risk_score": 7.0 if gap.get('business_risk') == 'high' else 5.0,
                            "ai_related": False,
                            "samm_function": gap.get('business_function', ''),
                            "samm_practice": gap.get('practice', '')
                        }
                        findings.append(samm_finding)
                
                self._logger.info(f"Hybrid approach extracted {len(findings)} findings, {len(threats_data)} threats, {len(samm_gaps)} SAMM gaps")
            else:
                # Optimized and comprehensive approaches
                findings = comprehensive_results.get('all_findings', [])
                threats_data = comprehensive_results.get('all_threats', [])
                
                # Add LLM findings to regular findings if any
                llm_findings = comprehensive_results.get('framework_analysis', {}).get('llm_findings', [])
                if llm_findings:
                    findings.extend(llm_findings)
                    self._logger.info(f"Added {len(llm_findings)} LLM-specific security findings")

                # Run the same deterministic review pipeline on the legacy
                # analyzers too — dedup, severity, verifier, and the
                # mitigation catalog apply regardless of analyzer path.
                try:
                    doc_chunks = chunk_document(content, doc_id=document_id)
                    findings, pipeline_metrics = await run_review_post_processing(
                        findings=findings,
                        components=components,
                        chunks=doc_chunks,
                        llm_service=self.llm_service,
                    )
                    comprehensive_results.setdefault("analysis_metrics", {})[
                        "pipeline"
                    ] = pipeline_metrics.as_dict()
                    self._logger.info(
                        "Non-hybrid review pipeline post-processing complete",
                        pipeline_metrics.as_dict(),
                    )
                except Exception as pipeline_err:
                    self._logger.warning(
                        "Review pipeline post-processing failed; using raw findings",
                        {"error": str(pipeline_err)},
                    )
            
            # Convert threat dictionaries to Threat objects
            threats = []
            for threat_data in threats_data:
                threat = Threat(
                    id=threat_data.get('id', str(uuid.uuid4())),
                    category=threat_data.get('tactic', threat_data.get('category', 'Unknown')),
                    title=threat_data.get('technique', threat_data.get('title', 'Security Threat')),
                    description=threat_data.get('description', ''),
                    component=threat_data.get('affected_components', [''])[0] if threat_data.get('affected_components') else '',
                    likelihood=threat_data.get('likelihood', 'medium'),
                    impact=threat_data.get('impact', 'medium'),
                    mitigation=threat_data.get('mitigation', ''),
                    attack_vector=threat_data.get('technique', ''),
                    affected_assets=threat_data.get('affected_components', []),
                    model=threat_data.get('framework', 'comprehensive')
                )
                threats.append(threat)
            
            # Extract risk summary and compliance data
            risk_summary = comprehensive_results.get('risk_summary', {})
            risk_metrics = risk_summary.get('risk_metrics', {})
            
            # Get compliance gaps
            compliance_gaps = comprehensive_results.get('compliance_gaps', [])
            nist_analysis = comprehensive_results.get('nist_analysis', {})
            cis_analysis = comprehensive_results.get('cis_analysis', {})
            
            # Create gap analysis from comprehensive results
            gap_analysis = GapAnalysis(
                missing_information=[
                    gap.get('title', '') for gap in compliance_gaps[:5]
                    if gap.get('compliance_status') == 'non-compliant'
                ],
                unclear_requirements=[
                    gap.get('title', '') for gap in compliance_gaps[:5]
                    if gap.get('compliance_status') == 'partial'
                ],
                security_gaps=[
                    self._finding_value(f, 'title', '') for f in findings[:5]
                    if self._finding_value(f, 'severity') in ['critical', 'high']
                ]
            )
            
            # Create comprehensive summary
            critical_count = risk_metrics.get('critical_count', len([f for f in findings if self._finding_value(f, 'severity') == 'critical']))
            high_count = risk_metrics.get('high_count', len([f for f in findings if self._finding_value(f, 'severity') == 'high']))
            medium_count = risk_metrics.get('medium_count', len([f for f in findings if self._finding_value(f, 'severity') == 'medium']))
            low_count = risk_metrics.get('low_count', len([f for f in findings if self._finding_value(f, 'severity') == 'low']))
            
            summary = {
                "executive_summary": f"Comprehensive security analysis completed for {document.filename}. Analyzed using OWASP Top 10, MITRE ATT&CK, NIST CSF, and CIS Controls. Found {len(findings)} OWASP/LLM security findings, {len(threats)} MITRE ATT&CK threats, and {len(compliance_gaps)} NIST/CIS compliance gaps across {len(comprehensive_results.get('stages_completed', []))} analysis stages.",
                "key_findings": [self._finding_value(f, 'title', '') for f in findings[:10]],
                "risk_overview": {
                    "critical_count": critical_count,
                    "high_count": high_count,
                    "medium_count": medium_count,
                    "low_count": low_count,
                    "overall_risk_level": risk_summary.get('overall_risk_level', 'medium')
                },
                "compliance_status": {
                    "nist_compliance": nist_analysis.get('overall_compliance', 'unknown'),
                    "cis_compliance": cis_analysis.get('overall_compliance', 'unknown'),
                    "total_compliance_gaps": len(compliance_gaps),
                    "overall_status": "partial_compliance" if compliance_gaps else "compliant"
                },
                "frameworks_analyzed": [
                    "OWASP Top 10",
                    "MITRE ATT&CK",
                    "NIST Cybersecurity Framework",
                    "CIS Controls"
                ],
                "remediation_roadmap": risk_summary.get('remediation_roadmap', {})
            }
            
            # Create response
            response = AnalysisResponse(
                analysis_id=analysis_id,
                document_id=document_id,
                document_title=document.filename if document else "Unknown",
                timestamp=datetime.utcnow(),
                status="completed",
                components=components,
                threats=threats,
                findings=[self._safe_convert_finding(f) for f in findings],
                detailed_risks=[],
                gap_analysis=gap_analysis,
                summary=summary,
                confidence_score=0.90,
                analysis_metadata={
                    "analysis_version": "4.1.0-reviewed",
                    "frameworks_used": ["OWASP Top 10 2025", "MITRE ATT&CK", "LLM Top 10"]
                    + (["NIST CSF", "CIS Controls", "OWASP SAMM"] if analysis_approach != "hybrid" else []),
                    "analysis_duration": (datetime.utcnow() - start_time).total_seconds(),
                    "analysis_approach": (
                        "hybrid_chunked" if analysis_approach == "hybrid"
                        else ("optimized_legacy" if analysis_approach == "optimized" else "multi_stage_comprehensive")
                    ),
                    "stages_completed": comprehensive_results.get('stages_completed', []),
                    "total_llm_calls": comprehensive_results.get(
                        "analysis_metrics", {}
                    ).get("llm_calls_used"),
                    "chunks_processed": comprehensive_results.get(
                        "analysis_metrics", {}
                    ).get("chunks_processed"),
                    "pipeline": comprehensive_results.get("analysis_metrics", {}).get("pipeline"),
                    "prompt_version": comprehensive_results.get(
                        "analysis_metrics", {}
                    ).get("prompt_version"),
                    "depth_focus": True,
                    "model_used": getattr(self.llm_service, "default_model", None),
                    "provider": getattr(self.llm_service, "default_provider", None),
                },
                raw_llm_output=json.dumps(comprehensive_results.get('analysis_metrics', {}), indent=2)
            )
            
            # Save to database
            self._logger.info("Saving analysis results to database", {
                'analysis_id': analysis_id
            })
            
            await self._save_analysis(response)
            
            # Calculate and update duration metrics
            completed_at = datetime.utcnow()
            total_duration = (completed_at - start_time).total_seconds()
            
            try:
                analysis_record = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
                if analysis_record:
                    analysis_record.completed_at = completed_at
                    analysis_record.duration_seconds = total_duration
                    analysis_record.status = "completed"
                    self.db.commit()
                    
                    self._logger.info("Updated analysis completion metrics", {
                        'analysis_id': analysis_id,
                        'total_duration_seconds': total_duration,
                        'completed_at': completed_at.isoformat()
                    })
            except Exception as e:
                self._logger.warning("Failed to update completion metrics", {
                    'analysis_id': analysis_id,
                    'error': str(e)
                })

            self._logger.info("=== SECURITY ANALYSIS COMPLETED SUCCESSFULLY ===", {
                'analysis_id': analysis_id,
                'total_findings': len(findings),
                'confidence_score': response.confidence_score,
                'duration_seconds': total_duration,
                'completed_at': completed_at.isoformat()
            })
            
            return response
            
        except Exception as e:
            # Calculate duration even for failed analysis
            completed_at = datetime.utcnow()
            total_duration = (completed_at - start_time).total_seconds()
            
            # Parse structured error for user-friendly message
            user_friendly_error = self._parse_llm_error(e)
            
            self._logger.error("=== SECURITY ANALYSIS FAILED ===", {
                'analysis_id': analysis_id,
                'document_id': document_id,
                'error': str(e),
                'error_type': type(e).__name__,
                'user_friendly_error': user_friendly_error,
                'duration_seconds': total_duration,
                'completed_at': completed_at.isoformat(),
                'stack_trace': traceback.format_exc()
            })
            
            # Update duration metrics for failed analysis (CAS — never clobber completed)
            try:
                rows = (
                    self.db.query(AnalysisTable)
                    .filter(
                        AnalysisTable.id == analysis_id,
                        AnalysisTable.status.in_(["pending", "processing"]),
                    )
                    .update(
                        {
                            "completed_at": completed_at,
                            "duration_seconds": total_duration,
                            "status": "failed",
                        },
                        synchronize_session=False,
                    )
                )
                self.db.commit()
                if rows:
                    self._logger.info("Updated failed analysis metrics", {
                        'analysis_id': analysis_id,
                        'total_duration_seconds': total_duration,
                        'completed_at': completed_at.isoformat()
                    })
                else:
                    self._logger.info(
                        "Skipped failed metrics update; analysis already terminal",
                        {"analysis_id": analysis_id},
                    )
            except Exception as db_err:
                self._logger.warning("Failed to update failed analysis metrics", {
                    'analysis_id': analysis_id,
                    'error': str(db_err)
                })
            
            # Create user-friendly error response and persist as AnalysisResponse
            # (passing a plain dict previously raised AttributeError in _save_analysis).
            error_finding = Finding(
                id="analysis-error",
                title="Analysis Error",
                description=f"Analysis failed: {user_friendly_error}",
                severity="high",
                priority="P1",
                source_type="internal_mandatory",
                recommendation=self._get_error_recommendation(user_friendly_error),
            )
            error_response = AnalysisResponse(
                analysis_id=analysis_id,
                document_id=document_id,
                document_title=f"Document {document_id}",
                timestamp=datetime.utcnow(),
                status="failed",
                components=[],
                threats=[],
                findings=[error_finding],
                detailed_risks=[],
                gap_analysis=GapAnalysis(
                    missing_information=[],
                    unclear_requirements=[],
                    security_gaps=[f"Analysis error: {user_friendly_error}"],
                ),
                summary={
                    "executive_summary": f"Analysis failed due to: {user_friendly_error}",
                    "key_findings": [],
                    "risk_overview": {
                        "critical_count": 0,
                        "high_count": 0,
                        "medium_count": 0,
                        "low_count": 0,
                        "overall_risk_level": "high",
                    },
                    "compliance_status": {
                        "compliant_areas": [],
                        "non_compliant_areas": ["Analysis process"],
                        "overall_status": "non_compliant",
                    },
                },
                confidence_score=0.0,
                analysis_metadata={
                    "analysis_version": "2.1.0",
                    "frameworks_used": [],
                    "analysis_duration": total_duration,
                    "reviewer_confidence": "Low",
                    "error_details": user_friendly_error,
                },
                raw_llm_output="",
            )
            
            # Save error response
            try:
                await self._save_analysis(error_response)
            except Exception as persist_err:
                self._logger.error("Failed to persist error response", {
                    'analysis_id': analysis_id,
                    'persist_error': str(persist_err)
                })

            # Never raise non-Exception objects (e.g., dict), it causes:
            # "exceptions must derive from BaseException"
            raise RuntimeError(user_friendly_error)

    async def _collect_minimal_context(self) -> List[Dict[str, Any]]:
        """Collect minimal context for one-shot analysis"""
        context_chunks = []
        
        try:
            # Focus on top security standards only
            critical_queries = [
                "OWASP Top 10 security requirements",
                "access control IDOR authorization",
                "authentication session management",
                "input validation injection prevention"
            ]
            
            for query in critical_queries:
                try:
                    # Context grounding should be read-only and fast. Avoid
                    # triggering auto-indexing during analysis status-sensitive
                    # paths because indexing can add substantial latency.
                    integration_docs = await self.integrations_manager.search_all(
                        query,
                        limit=3,
                        auto_index=False,
                    )
                    for doc in integration_docs:
                        context_chunks.append({
                            'source_type': 'INTERNAL_KB' if doc.source_type in ['confluence', 'notion', 'custom'] else 'EXTERNAL_ASVS',
                            'title': doc.title,
                            'url': doc.source_url,
                            'content': doc.content[:400],  # Limit content for token efficiency
                            'relevance': doc.security_relevance
                        })
                except Exception as e:
                    self._logger.debug(f"Context search failed for '{query}': {e}")
            
            # Sort by relevance and limit
            context_chunks = sorted(context_chunks, key=lambda x: x.get('relevance', 0), reverse=True)[:8]
            
            self._logger.info(f"Collected {len(context_chunks)} minimal context chunks")
            
        except Exception as e:
            self._logger.warning(f"Context collection failed: {e}")
        
        return context_chunks
    
    async def _generate_quick_image_findings(self, image_analysis_results: Dict[str, Any]) -> List[Finding]:
        """Generate quick image findings without additional LLM calls"""
        findings = []
        
        try:
            security_relevant_count = image_analysis_results.get('security_relevant_images', 0)
            if security_relevant_count > 0:
                finding = Finding(
                    id=str(uuid.uuid4()),
                    title="Security-Relevant Images Detected",
                    description=f"Found {security_relevant_count} images that may contain security-relevant information.",
                    severity="medium",
                    priority=Priority.P2,
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation="Review detected images for sensitive information and ensure proper data handling.",
                    evidence=f"Image analysis detected {security_relevant_count} security-relevant images"
                )
                findings.append(finding)
                
        except Exception as e:
            self._logger.error(f"Error generating image findings: {e}")
        
        return findings
    
    async def _generate_lightweight_gap_analysis(self, components: List[Component], content: str) -> GapAnalysis:
        """Generate lightweight gap analysis without LLM"""
        missing_info = []
        unclear_reqs = []
        security_gaps = []
        
        # Basic rule-based gap analysis
        if len(components) < 3:
            missing_info.append("Limited component details identified")
        
        if "authentication" not in content.lower():
            security_gaps.append("Authentication mechanisms not clearly described")
        
        if "encryption" not in content.lower() and "tls" not in content.lower():
            security_gaps.append("Data encryption requirements not specified")
        
        return GapAnalysis(
            missing_information=missing_info,
            unclear_requirements=unclear_reqs,
            security_gaps=security_gaps
        )
    
    async def _generate_detailed_risks_for_high_priority(self, findings: List[Finding], components: List[Component]) -> List[DetailedRisk]:
        """Generate detailed risks for high-priority findings only"""
        detailed_risks = []
        
        high_priority_findings = [f for f in findings if f.priority in [Priority.P0, Priority.P1]]
        
        for finding in high_priority_findings[:5]:  # Limit to top 5 for performance
            risk = DetailedRisk(
                risk_id=str(uuid.uuid4()),
                category=finding.severity,
                title=finding.title,
                description=finding.description,
                likelihood="medium" if finding.priority == Priority.P1 else "high",
                impact="high" if finding.priority == Priority.P0 else "medium",
                risk_score=8.5 if finding.priority == Priority.P0 else 6.5,
                affected_components=[finding.component] if finding.component else [],
                recommendations={
                    "immediate": [finding.recommendation] if finding.recommendation else ["Review and address the identified issue"],
                    "short_term": ["Implement security controls"],
                    "long_term": ["Regular security assessments"]
                }
            )
            detailed_risks.append(risk)
        
        return detailed_risks
    
    async def _generate_lightweight_summary(self, components: List[Component], threats: List[Threat], findings: List[Finding]) -> Dict[str, Any]:
        """Generate lightweight summary without additional LLM calls"""
        
        p0_count = len([f for f in findings if f.priority == Priority.P0])
        p1_count = len([f for f in findings if f.priority == Priority.P1])
        p2_count = len([f for f in findings if f.priority == Priority.P2])
        p3_count = len([f for f in findings if f.priority == Priority.P3])
        
        overall_risk = "critical" if p0_count > 0 else "high" if p1_count > 2 else "medium"
        
        return {
            "executive_summary": f"Analysis identified {len(findings)} security findings across {len(components)} components. {p0_count + p1_count} high-priority issues require immediate attention.",
            "key_findings": [f.title for f in findings[:5]],
            "risk_overview": {
                "critical_count": p0_count,
                "high_count": p1_count,
                "medium_count": p2_count,
                "low_count": p3_count,
                "overall_risk_level": overall_risk
            },
            "component_summary": {
                "total_components": len(components),
                "component_types": list(set([c.type for c in components]))
            },
            "optimization_summary": {
                "analysis_method": "one_shot_optimized",
                "llm_calls_required": 1,
                "estimated_performance_gain": "75%+ reduction in LLM calls"
            }
        }
    
    async def _calculate_confidence_score(self, findings: List[Finding]) -> float:
        """Calculate confidence score based on analysis quality"""
        if not findings:
            return 0.3
        
        # Base confidence on number and quality of findings
        detailed_findings = sum(1 for f in findings if len(f.description) > 100)
        high_priority_findings = sum(1 for f in findings if f.priority in [Priority.P0, Priority.P1])
        
        confidence = 0.6  # Base confidence
        confidence += min(len(findings) * 0.02, 0.2)  # Up to 0.2 for quantity
        confidence += min(detailed_findings * 0.03, 0.15)  # Up to 0.15 for quality
        confidence += min(high_priority_findings * 0.05, 0.1)  # Up to 0.1 for high priority
        
        return min(confidence, 0.95)

    async def _extract_components(self, content: str, features: List[str] = None) -> List[Component]:
        """Extract system components from document content"""
        logger.debug("Starting component extraction", {
            'content_length': len(content),
            'content_preview': content[:100] + "..." if len(content) > 100 else content
        })
        
        components = []
        
        # Common component patterns
        patterns = {
            "database": r"(?:database|db|data store|storage)[:\s]+([^\n,;]+)",
            "api": r"(?:api|rest|endpoint|service)[:\s]+([^\n,;]+)",
            "queue": r"(?:queue|message|event|kafka|rabbitmq)[:\s]+([^\n,;]+)",
            "cache": r"(?:cache|redis|memcached)[:\s]+([^\n,;]+)",
            "load_balancer": r"(?:load\s*balancer|lb|nginx|haproxy)[:\s]+([^\n,;]+)",
            "firewall": r"(?:firewall|waf|security\s*group)[:\s]+([^\n,;]+)",
            "auth": r"(?:auth|authentication|oauth|jwt|sso)[:\s]+([^\n,;]+)"
        }
        
        component_count = 0
        for comp_type, pattern in patterns.items():
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                component_name = match.strip()
                if component_name and len(component_name) > 2:  # Filter out very short matches
                    # Map component to features
                    related_features = ThreatModelMapper.map_component_to_features(
                        component_name,
                        f"{comp_type.title()} component",
                        features or []
                    ) if features else None
                    
                    component = Component(
                        id=str(uuid.uuid4()),
                        name=component_name,
                        type=comp_type,
                        description=f"{comp_type.title()} component: {component_name}",
                        trust_boundary=self._determine_trust_boundary(comp_type, content),
                        related_features=related_features
                    )
                    components.append(component)
                    component_count += 1
        
        logger.info(f"Component extraction completed", {
            'total_components': len(components),
            'component_types': list(set([comp.type for comp in components])),
            'matches_found': component_count
        })
        
        return components

    async def _perform_threat_modeling(self, components: List[Component], content: str, features: List[str] = None) -> List[Threat]:
        """Perform comprehensive threat modeling using multiple frameworks"""
        try:
            logger.info(f"Starting threat modeling with {len(components)} components")
            # Use the comprehensive threat modeling service
            threat_analysis = await self.threat_modeling_service.analyze_threats_comprehensive(
                components=components,
                content=content
            )
            
            logger.info(f"Threat analysis completed, got {len(threat_analysis.threats)} threats")
            # ThreatAnalysisResult is a dataclass, access attributes directly
            threats = threat_analysis.threats
            
        except Exception as e:
            logger.error(f"Threat modeling failed: {e}", exc_info=True)
            return []
        
        # Enrich threats with multiple threat model mappings
        enriched_threats = []
        for i, threat in enumerate(threats):
            try:
                if threat is None:
                    continue
                threat_dict = threat.model_dump() if hasattr(threat, 'model_dump') else threat.__dict__
                if threat_dict is None:
                    continue
                # Add feature context
                if features:
                    threat_dict['affected_features'] = ThreatModelMapper.map_component_to_features(
                        threat.component or "",
                        threat.description,
                        features
                    )
                # Enrich with OWASP, CWE, MITRE mappings
                enriched_dict = ThreatModelMapper.enrich_threat(threat_dict)
                if enriched_dict:  # Only add if enrichment succeeded
                    enriched_threats.append(Threat(**enriched_dict))
                else:
                    # Add the original threat without enrichment
                    enriched_threats.append(threat)
            except Exception as e:
                logger.error(f"Error enriching threat {i}: {e}")
                # Add the original threat without enrichment
                enriched_threats.append(threat)
        
        logger.info(f"Comprehensive threat analysis completed", {
            'total_threats': threat_analysis.total_threats,
            'high_risk_threats': threat_analysis.high_risk_threats,
            'model_used': threat_analysis.model_used,
            'enriched_count': len(enriched_threats)
        })
        
        return enriched_threats
    
    async def _fallback_stride_analysis(self, components: List[Component], content: str) -> List[Threat]:
        """Fallback basic STRIDE analysis if comprehensive analysis fails"""
        threats = []
        
        # STRIDE categories
        stride_categories = {
            "Spoofing": "Identity impersonation attacks",
            "Tampering": "Data modification attacks",
            "Repudiation": "Denial of actions",
            "Information Disclosure": "Data exposure",
            "Denial of Service": "Service availability attacks",
            "Elevation of Privilege": "Unauthorized access"
        }
        
        for component in components:
            for category, description in stride_categories.items():
                # Generate threat based on component type and STRIDE category
                threat_description = f"{category} threat against {component.name} ({component.type})"
                
                threats.append(Threat(
                    id=str(uuid.uuid4()),
                    category=category,
                    description=threat_description,
                    likelihood="Medium",
                    impact="Medium"
                ))
        
        return threats

    async def _generate_findings(self, components: List[Component], threats: List[Threat], content: str, features: List[str] = None, image_analysis_results: Dict[str, Any] = None) -> tuple[List[Finding], Dict[str, Any], str]:
        """Generate security findings based on policies and best practices"""
        findings = []
        context_chunks = []
        document_summary = {}
        raw_output = ""  # Store raw LLM output
        
        # Process image-based findings
        if image_analysis_results and image_analysis_results.get('image_findings'):
            logger.debug("Processing image-based security findings")
            image_findings = await self._generate_image_findings(image_analysis_results)
            findings.extend(image_findings)
            logger.info(f"Generated {len(image_findings)} image-based findings")
        
        # Collect context from multiple knowledge sources
        try:
            # Enhanced search queries for comprehensive security analysis
            search_queries = [
                # Access Control & Authorization
                "IDOR insecure direct object reference authorization bypass privilege escalation",
                "horizontal vertical privilege escalation access control vulnerabilities authentication",
                "API security authorization Bearer token OAuth JWT validation scope",
                "GraphQL authorization field-level access control bypass",
                
                # Cryptography & Data Protection
                "encryption requirements AES RSA TLS cryptographic failures key management",
                "password hashing bcrypt Argon2 salt key derivation PBKDF2 HKDF",
                "TLS configuration certificate validation cipher suite security",
                "post-quantum cryptography migration planning algorithm selection",
                
                # Injection & Input Validation
                "SQL injection NoSQL injection parameterized queries ORM stored procedures",
                "command injection shell argument validation XSS output encoding CSP",
                "LDAP injection XPath XXE template injection GraphQL injection",
                
                # Business Logic & Design Flaws
                "race conditions TOCTOU business logic flaws workflow bypass state manipulation",
                "economic logic price manipulation discount abuse refund fraud rate limiting",
                "AI ML security model inversion data poisoning adversarial inputs",
                "zero trust architecture defense in depth fail secure design patterns",
                
                # Configuration & Infrastructure
                "security misconfiguration default credentials debug modes verbose errors",
                "cloud security misconfiguration AWS GCP Azure IAM roles storage exposure",
                "container security Docker Kubernetes microservices service mesh",
                "CI/CD pipeline security infrastructure as code supply chain security",
                
                # Authentication & Session Management
                "multi-factor authentication MFA bypass session management fixation hijacking",
                "credential storage password policies reset flows token entropy biometric",
                "OAuth OpenID Connect social login WebAuthn passwordless authentication",
                
                # API & SSRF
                "server-side request forgery SSRF URL validation network segmentation",
                "API security mass assignment over-posting REST GraphQL vulnerabilities",
                "webhook security callback poisoning file upload SSRF image rendering",
                
                # Logging & Monitoring
                "security logging monitoring audit trail SIEM integration threat intelligence",
                "information disclosure error messages sensitive data logs behavioral analytics",
                "cloud monitoring API abuse detection anomaly monitoring intrusion detection",
                
                # Data Integrity & Supply Chain
                "software data integrity failures insecure deserialization code signing",
                "vulnerable outdated components dependency management CVE SBOM supply chain",
                "blockchain smart contract reentrancy integer overflow firmware OTA updates"
            ]
            
            for query in search_queries:
                try:
                    integration_docs = await self.integrations_manager.search_all(query, limit=5)
                    for doc in integration_docs:
                        context_chunks.append({
                            'source_type': 'INTERNAL_KB' if doc.source_type in ['confluence', 'notion', 'custom'] else 'EXTERNAL_ASVS',
                            'title': doc.title,
                            'url': doc.source_url,
                            'content': doc.content,
                            'relevance': doc.security_relevance
                        })
                except Exception as e:
                    self._logger.warning(f"Integration search failed for query '{query}': {e}")
            
            # Search custom knowledge sources
            try:
                custom_docs = await self.custom_knowledge_service.search_knowledge_sources(
                    user_id=self.user_id,
                    query="security requirements standards policies",
                    limit=10
                )
                for custom_doc in custom_docs:
                    context_chunks.append({
                        'source_type': 'INTERNAL_KB',
                        'title': custom_doc.get('source_name', 'Custom Knowledge'),
                        'url': custom_doc.get('url', ''),
                        'content': custom_doc.get('content', ''),
                        'relevance': custom_doc.get('score', 0.5) * 10
                    })
            except Exception as e:
                self._logger.warning(f"Custom knowledge search failed: {e}")
            
            # Deduplicate and sort by relevance
            unique_chunks = {}
            for chunk in context_chunks:
                chunk_key = f"{chunk['title']}_{chunk['url']}"
                if chunk_key not in unique_chunks or chunk['relevance'] > unique_chunks[chunk_key]['relevance']:
                    unique_chunks[chunk_key] = chunk
            
            context_chunks = sorted(unique_chunks.values(), key=lambda x: x.get('relevance', 0), reverse=True)[:15]
            
            logger.info(f"Collected {len(context_chunks)} context chunks for security analysis", {
                'internal_kb': len([c for c in context_chunks if c['source_type'] == 'INTERNAL_KB']),
                'external_asvs': len([c for c in context_chunks if c['source_type'] == 'EXTERNAL_ASVS'])
            })
            
        except Exception as e:
            self._logger.warning(f"Context collection failed: {e}")
        
        # Use LLM for comprehensive analysis with context (one-shot optimization when enabled)
        try:
            if use_one_shot:
                # Use one-shot optimization
                self._logger.info("Using one-shot LLM optimization", {
                    'analysis_id': analysis_id,
                    'content_length': len(content),
                    'context_chunks_count': len(context_chunks) if context_chunks else 0
                })
                
                one_shot_result = await self.llm_service.perform_comprehensive_analysis(
                    content=content,
                    user_id=self.user_id,
                    context_chunks=context_chunks if context_chunks else None
                )
                
                # Extract results from one-shot analysis
                components = one_shot_result.get("components", components)  # Use existing components if none returned
                threats = one_shot_result.get("threats", threats)  # Use existing threats if none returned
                llm_findings = one_shot_result.get("findings", [])
                document_summary = one_shot_result.get("document_summary", {})
                raw_output = one_shot_result.get("raw_output", "")
                
                # Add one-shot metadata
                analysis_metadata = one_shot_result.get("analysis_metadata", {
                    "analysis_type": "one_shot_optimized",
                    "llm_calls_required": 1,
                    "llm_calls_saved": 3
                })
                
            else:
                # Use traditional multi-call analysis
                self._logger.info("Using traditional multi-call analysis", {
                    'analysis_id': analysis_id
                })
                
                llm_result = await self.llm_service.analyze_security(
                    components=components,
                    content=content,
                    user_id=self.user_id,
                    context_chunks=context_chunks if context_chunks else None
                )
                
                # Extract findings and document summary from LLM result
                if isinstance(llm_result, dict) and 'findings' in llm_result:
                    llm_findings = llm_result.get('findings', [])
                    document_summary = llm_result.get('document_summary', {})
                    raw_output = llm_result.get('raw_output', "")
                else:
                    llm_findings = llm_result if isinstance(llm_result, list) else []
                    document_summary = {}
                    raw_output = f"Legacy LLM analysis format.\n\nGenerated {len(llm_findings)} findings:\n" + "\n".join([f"- {finding.title}: {finding.description}" for finding in llm_findings])
                
                analysis_metadata = {
                    "analysis_type": "traditional_multi_call",
                    "llm_calls_required": 4,
                    "llm_calls_saved": 0
                }
            
            # Process findings from either approach with validation
            if isinstance(llm_findings, list):
                for finding in llm_findings:
                    if isinstance(finding, Finding):
                        # Already a Finding object, add directly
                        findings.append(finding)
                    elif isinstance(finding, dict):
                        try:
                            # Convert dict to Finding object with validation
                            findings.append(Finding(**finding))
                        except Exception as finding_error:
                            self._logger.warning(f"Invalid finding data, creating fallback: {finding_error}")
                            # Create a minimal Finding object
                            findings.append(Finding(
                                id=finding.get('id', str(uuid.uuid4())),
                                title=finding.get('title', 'Invalid Finding'),
                                description=finding.get('description', str(finding)),
                                severity=finding.get('severity', 'medium'),
                                priority=finding.get('priority', 'P3'),
                                source_type=finding.get('source_type', 'best_practice')
                            ))
                    else:
                        self._logger.warning(f"Invalid finding type: {type(finding)}")
            else:
                self._logger.warning(f"LLM findings is not a list: {type(llm_findings)}")
            
            # Validate document summary
            if isinstance(document_summary, dict):
                document_summary = self._validate_document_summary(document_summary)
            else:
                self._logger.warning(f"Document summary is not a dict: {type(document_summary)}")
                document_summary = {}
            
            # Ensure raw_output exists
            if not raw_output:
                raw_output = f"LLM analysis completed successfully but raw output was not provided.\n\nGenerated {len(findings)} findings:\n" + "\n".join([f"- {finding.title}: {finding.description}" for finding in findings])
                
        except Exception as extract_error:
            self._logger.error(f"Error extracting LLM results: {extract_error}")
            # Do not fabricate fallback findings. Persist/propagate the failure.
            raw_output = f"Error extracting LLM results: {extract_error}"
                
            # Log results safely
            self._logger.info(f"LLM analysis generated {len(findings)} findings")
            
            if document_summary:
                self._logger.info(f"Document summary captured", {
                    'purpose': self._safe_str(document_summary.get('purpose', 'N/A'))[:100],
                    'components_count': len(document_summary.get('key_components', [])),
                    'controls_count': len(document_summary.get('existing_controls', []))
                })
                
        except Exception as e:
            self._logger.warning(f"LLM security analysis failed: {str(e)}")
            # Do not fabricate fallback findings. Propagate failure so analysis is marked failed.
            raw_output = f"LLM Analysis Failed. Error: {str(e)}"
            raise
        
        return findings, document_summary, raw_output

    async def _generate_document_summary(self, content: str, components: List[Component], analysis_id: str) -> Dict[str, Any]:
        """Generate document summary once and store in database"""
        try:
            logger.debug("Generating document summary at end of analysis")
            
            # Check if document summary already exists in database
            existing_analysis = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            if existing_analysis and existing_analysis.summary:
                # Extract document summary from existing analysis summary
                existing_summary = existing_analysis.summary
                if isinstance(existing_summary, dict) and 'document_summary' in existing_summary:
                    doc_summary = existing_summary['document_summary']
                    logger.info("Retrieved existing document summary from database", {
                        'purpose_length': len(doc_summary.get('purpose', '')),
                        'components_count': len(doc_summary.get('key_components', [])),
                        'controls_count': len(doc_summary.get('existing_controls', []))
                    })
                    return doc_summary
            
            # Generate new document summary
            if hasattr(self.llm_service, 'generate_document_summary'):
                # Use dedicated document summary generation method if available
                doc_summary = await self.llm_service.generate_document_summary(
                    document_content=content,
                    document_title="Security Analysis Document"
                )
            else:
                # Fallback: create a basic summary from components and content
                doc_summary = {
                    "purpose": "Security analysis of system design and architecture",
                    "scope": "System components and security controls identified in the document",
                    "key_components": [comp.name for comp in components],
                    "data_flows": ["Data flows identified during component analysis"],
                    "trust_boundaries": ["Trust boundaries identified during threat modeling"],
                    "existing_controls": ["Security controls documented in the source material"],
                    "missing_threat_models": ["Threat models that may need additional analysis"]
                }
            
            # Store document summary in database
            if existing_analysis:
                # Update existing analysis summary to include document summary
                current_summary = existing_analysis.summary or {}
                current_summary['document_summary'] = doc_summary
                existing_analysis.summary = current_summary
                self.db.commit()
                
                logger.info("Document summary generated and stored in database", {
                    'analysis_id': analysis_id,
                    'purpose_length': len(doc_summary.get('purpose', '')),
                    'components_count': len(doc_summary.get('key_components', [])),
                    'controls_count': len(doc_summary.get('existing_controls', []))
                })
            
            return doc_summary
            
        except Exception as e:
            logger.warning(f"Failed to generate document summary: {e}")
            # Return empty summary if generation fails
            return {}

    async def _generate_image_findings(self, image_analysis_results: Dict[str, Any]) -> List[Finding]:
        """Generate security findings from image analysis results with threat modeling integration"""
        image_findings = []
        
        try:
            image_findings_data = image_analysis_results.get('image_findings', [])
            threat_analysis = image_analysis_results.get('threat_analysis', {})
            
            for image_finding in image_findings_data:
                if not image_finding.get('security_relevant', False):
                    continue
                
                filename = image_finding.get('filename', '')
                potential_issues = image_finding.get('potential_issues', [])
                threat_modeling = image_finding.get('threat_modeling', {})
                
                # Create findings for each potential security issue
                for issue in potential_issues:
                    severity = "medium"
                    priority = Priority.P2
                    
                    # Higher priority for sensitive information
                    if any(keyword in issue.lower() for keyword in ['password', 'credential', 'key', 'token', 'secret']):
                        severity = "high"
                        priority = Priority.P1
                    
                    # Enhanced recommendation with threat modeling
                    recommendation = f"Review image '{filename}' for sensitive information and consider redacting or replacing with a sanitized version."
                    
                    # Add threat modeling recommendations if available
                    if threat_modeling.get('security_recommendations'):
                        security_recs = threat_modeling.get('security_recommendations', [])
                        if security_recs:
                            recommendation += f" Threat modeling recommendations: {'; '.join(security_recs[:2])}."
                    
                    # Add priority actions if available
                    if threat_modeling.get('priority_actions'):
                        priority_actions = threat_modeling.get('priority_actions', [])
                        if priority_actions:
                            recommendation += f" Priority actions: {'; '.join(priority_actions)}."
                    
                    finding = Finding(
                        id=str(uuid.uuid4()),
                        title=f"Image Security Issue: {filename}",
                        description=f"Security concern detected in image '{filename}': {issue}",
                        severity=severity,
                        priority=priority,
                        component=f"Image: {filename}",
                        source_type=SourceType.INTERNAL_MANDATORY,
                        recommendation=recommendation,
                        evidence=f"Image filename: {filename} - Issue: {issue}",
                        # Add threat modeling metadata
                        stride_categories=self._extract_stride_categories_from_issue(issue, threat_modeling),
                        affected_features=self._extract_affected_features_from_image(filename, threat_modeling)
                    )
                    image_findings.append(finding)
            
            # Add comprehensive image threat analysis summary
            security_relevant_count = image_analysis_results.get('security_relevant_images', 0)
            if security_relevant_count > 0:
                summary_description = f"Found {security_relevant_count} images that may contain security-relevant information."
                
                # Add threat analysis summary
                if threat_analysis.get('total_image_threats', 0) > 0:
                    summary_description += f" Threat modeling identified {threat_analysis.get('total_image_threats', 0)} potential threats from these images."
                    
                    # Add risk distribution
                    risk_dist = threat_analysis.get('threat_summary', {}).get('risk_distribution', {})
                    if risk_dist:
                        high_risk = risk_dist.get('high', 0)
                        medium_risk = risk_dist.get('medium', 0)
                        low_risk = risk_dist.get('low', 0)
                        
                        if high_risk > 0:
                            summary_description += f" High-risk images: {high_risk}."
                        if medium_risk > 0:
                            summary_description += f" Medium-risk images: {medium_risk}."
                        if low_risk > 0:
                            summary_description += f" Low-risk images: {low_risk}."
                
                summary_finding = Finding(
                    id=str(uuid.uuid4()),
                    title="Security-Relevant Images with Threat Analysis",
                    description=summary_description,
                    severity="medium",
                    priority=Priority.P2,
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation="Review all detected images for sensitive information and ensure proper data handling procedures are followed. Address high-risk images immediately according to threat modeling recommendations.",
                    evidence=f"Image analysis detected {security_relevant_count} security-relevant images with {threat_analysis.get('total_image_threats', 0)} identified threats",
                    # Add threat modeling metadata
                    stride_categories=["Information Disclosure", "Tampering"],
                    affected_features=["Image Security", "Diagram Analysis"]
                )
                image_findings.append(summary_finding)
            
            # Add individual high-risk image findings
            if threat_analysis.get('high_risk_images', 0) > 0:
                high_risk_finding = Finding(
                    id=str(uuid.uuid4()),
                    title="High-Risk Security Images Detected",
                    description=f"Found {threat_analysis.get('high_risk_images', 0)} high-risk images that may contain sensitive information such as passwords, keys, or credentials. These require immediate attention.",
                    severity="high",
                    priority=Priority.P1,
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation="IMMEDIATE: Review and redact sensitive information from high-risk images. Restrict access to authorized personnel only.",
                    evidence=f"Threat analysis identified {threat_analysis.get('high_risk_images', 0)} high-risk images requiring immediate action",
                    stride_categories=["Information Disclosure", "Elevation of Privilege"],
                    affected_features=["Image Security", "Credential Management"]
                )
                image_findings.append(high_risk_finding)
                image_findings.append(summary_finding)
                
        except Exception as e:
            logger.error(f"Error generating image findings: {e}")
            # Add a fallback finding
            error_finding = Finding(
                id=str(uuid.uuid4()),
                title="Image Analysis Error",
                description=f"An error occurred during image analysis: {str(e)}",
                severity="low",
                priority=Priority.P3,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Review image analysis configuration and try again.",
                evidence=f"Error: {str(e)}"
            )
            image_findings.append(error_finding)
        
        return image_findings
    
    def _extract_stride_categories_from_issue(self, issue: str, threat_modeling: Dict[str, Any]) -> List[str]:
        """Extract STRIDE categories from image issue and threat modeling"""
        stride_categories = []
        
        # Check threat modeling for STRIDE information
        stride_threats = threat_modeling.get('stride_threats', [])
        for stride_threat in stride_threats:
            threat_type = stride_threat.get('type', '')
            if threat_type:
                stride_categories.append(threat_type)
        
        # Add categories based on issue content
        issue_lower = issue.lower()
        if any(keyword in issue_lower for keyword in ['information', 'disclosure', 'expose', 'reveal']):
            stride_categories.append('Information Disclosure')
        if any(keyword in issue_lower for keyword in ['tamper', 'modify', 'alter', 'change']):
            stride_categories.append('Tampering')
        if any(keyword in issue_lower for keyword in ['spoof', 'impersonate', 'fake', 'forgery']):
            stride_categories.append('Spoofing')
        if any(keyword in issue_lower for keyword in ['repudiation', 'deny', 'non-repudiation']):
            stride_categories.append('Repudiation')
        if any(keyword in issue_lower for keyword in ['dos', 'denial', 'availability']):
            stride_categories.append('Denial of Service')
        if any(keyword in issue_lower for keyword in ['privilege', 'escalate', 'elevation']):
            stride_categories.append('Elevation of Privilege')
        
        return list(set(stride_categories))  # Remove duplicates
    
    def _extract_affected_features_from_image(self, filename: str, threat_modeling: Dict[str, Any]) -> List[str]:
        """Extract affected features from image filename and threat modeling"""
        features = []
        
        # Add basic image-related features
        features.append('Image Security')
        features.append('Diagram Analysis')
        
        # Extract features from filename
        filename_lower = filename.lower()
        if any(keyword in filename_lower for keyword in ['architecture', 'network', 'topology']):
            features.append('Architecture Security')
        if any(keyword in filename_lower for keyword in ['auth', 'authentication', 'login']):
            features.append('Authentication')
        if any(keyword in filename_lower for keyword in ['firewall', 'security', 'dmz']):
            features.append('Security Controls')
        if any(keyword in filename_lower for keyword in ['data', 'database', 'storage']):
            features.append('Data Protection')
        if any(keyword in filename_lower for keyword in ['api', 'gateway', 'service']):
            features.append('API Security')
        
        # Add features from threat modeling recommendations
        recommendations = threat_modeling.get('security_recommendations', [])
        for rec in recommendations:
            if 'architecture' in rec.lower():
                features.append('Architecture Security')
            if 'authentication' in rec.lower():
                features.append('Authentication')
            if 'access' in rec.lower():
                features.append('Access Control')
            if 'data' in rec.lower():
                features.append('Data Protection')
        
        return list(set(features))  # Remove duplicates

    def _validate_document_summary(self, doc_summary: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and sanitize document summary structure"""
        validated_summary = {}
        
        # Validate and sanitize known fields
        if 'purpose' in doc_summary and doc_summary['purpose']:
            validated_summary['purpose'] = self._safe_str(doc_summary['purpose'])
        
        if 'scope' in doc_summary and doc_summary['scope']:
            validated_summary['scope'] = self._safe_str(doc_summary['scope'])
        
        if 'key_components' in doc_summary:
            components = doc_summary['key_components']
            if isinstance(components, list):
                validated_summary['key_components'] = [self._safe_str(comp) for comp in components if comp]
            else:
                self._logger.warning(f"key_components is not a list: {type(components)}")
        
        if 'existing_controls' in doc_summary:
            controls = doc_summary['existing_controls']
            if isinstance(controls, list):
                validated_summary['existing_controls'] = [self._safe_str(control) for control in controls if control]
            else:
                self._logger.warning(f"existing_controls is not a list: {type(controls)}")
        
        # Include any other fields safely
        for key, value in doc_summary.items():
            if key not in ['purpose', 'scope', 'key_components', 'existing_controls']:
                if isinstance(value, (str, int, float, bool)):
                    validated_summary[key] = value
                elif isinstance(value, list):
                    validated_summary[key] = [self._safe_str(item) for item in value if item]
                elif isinstance(value, dict):
                    validated_summary[key] = {k: self._safe_str(v) for k, v in value.items() if v}
                else:
                    self._logger.warning(f"Skipping document summary field '{key}' with type {type(value)}")
        
        return validated_summary
    
    def _safe_str(self, value: Any) -> str:
        """Safely convert any value to string, handling None and other types"""
        if value is None:
            return ''
        elif isinstance(value, str):
            return value.strip()
        elif isinstance(value, (int, float)):
            return str(value)
        elif isinstance(value, bool):
            return str(value)
        else:
            try:
                return str(value).strip()
            except Exception:
                self._logger.warning(f"Cannot convert value to string: {type(value)}")
                return ''

    def _generate_fallback_findings(self, components: List[Component], content: str) -> List[Finding]:
        """Generate comprehensive security findings when LLM analysis fails"""
        findings = []
        
        # Basic security checks based on content analysis
        content_lower = content.lower()
        
        # OWASP Top 10 2021/2025 Comprehensive Checks
        
        # A01: Broken Access Control
        if 'authentication' not in content_lower and 'auth' not in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Authentication Mechanisms Not Documented",
                description="The document does not mention authentication mechanisms, which are critical for security. This could lead to broken access control vulnerabilities (OWASP A01). Consider documenting how users authenticate and what security controls are in place.",
                severity="high",
                priority=Priority.P1,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Document authentication mechanisms, including multi-factor authentication, session management, and credential storage practices. Implement proper authorization checks for all sensitive operations.",
                stride_categories=["Spoofing", "Tampering"],
                owasp_categories=["A01: Broken Access Control"],
                cwe_ids=["CWE-287", "CWE-306"]
            ))
        
        # Check for IDOR vulnerabilities
        if any('api' in comp.name.lower() or 'endpoint' in comp.name.lower() for comp in components):
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Potential IDOR Vulnerability in API Endpoints",
                description="API endpoints detected but authorization checks not documented. This could lead to Insecure Direct Object Reference (IDOR) vulnerabilities where users can access other users' data.",
                severity="critical",
                priority=Priority.P0,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement proper authorization checks for all API endpoints. Verify that users can only access their own resources unless explicitly authorized.",
                stride_categories=["Spoofing", "Tampering", "Information Disclosure"],
                owasp_categories=["A01: Broken Access Control"],
                cwe_ids=["CWE-639", "CWE-285"],
                component="API Endpoints"
            ))
        
        # A02: Cryptographic Failures
        if 'encryption' not in content_lower and 'encrypt' not in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Data Encryption Not Specified",
                description="The document does not specify encryption requirements for data at rest or in transit. This represents a cryptographic failure (OWASP A02) and could expose sensitive data.",
                severity="high",
                priority=Priority.P1,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Specify encryption requirements for data at rest (AES-256-GCM) and in transit (TLS 1.3). Document key management practices using KMS/HSM.",
                stride_categories=["Information Disclosure"],
                owasp_categories=["A02: Cryptographic Failures"],
                cwe_ids=["CWE-311", "CWE-327"]
            ))
        
        # Check for password security
        if 'password' in content_lower and ('hash' not in content_lower or 'bcrypt' not in content_lower):
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Weak Password Storage Detected",
                description="Password handling mentioned but proper hashing (bcrypt/Argon2) not specified. This could lead to credential theft in case of database breach.",
                severity="high",
                priority=Priority.P1,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement proper password hashing using bcrypt or Argon2 with appropriate salt. Never store plaintext passwords.",
                stride_categories=["Information Disclosure"],
                owasp_categories=["A02: Cryptographic Failures", "A07: Authentication Failures"],
                cwe_ids=["CWE-532", "CWE-916"]
            ))
        
        # A03: Injection
        if any('database' in comp.name.lower() or 'sql' in comp.name.lower() for comp in components):
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="SQL Injection Risk Not Addressed",
                description="Database components detected but SQL injection protection not mentioned. This could allow attackers to execute arbitrary SQL commands.",
                severity="critical",
                priority=Priority.P0,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Use parameterized queries or ORM with proper input validation. Never concatenate user input into SQL queries.",
                stride_categories=["Injection", "Tampering"],
                owasp_categories=["A03: Injection"],
                cwe_ids=["CWE-89", "CWE-943"],
                component="Database Layer"
            ))
        
        # A04: Insecure Design - Business Logic
        if 'workflow' in content_lower or 'process' in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Business Logic Security Not Analyzed",
                description="Workflow processes detected but business logic security not addressed. This could lead to race conditions, state manipulation, or economic abuse.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Conduct threat modeling on all business workflows. Check for race conditions (TOCTOU), parameter tampering, and logic bypasses.",
                stride_categories=["Tampering", "Repudiation"],
                owasp_categories=["A04: Insecure Design"],
                cwe_ids=["CWE-362", "CWE-843"]
            ))
        
        # A05: Security Misconfiguration
        if 'production' in content_lower and ('debug' not in content_lower or 'security' not in content_lower):
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Production Security Configuration Not Specified",
                description="Production environment mentioned but security configuration not documented. This could lead to security misconfigurations.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Document production security hardening: disable debug modes, remove default credentials, configure security headers, implement proper logging.",
                stride_categories=["Information Disclosure"],
                owasp_categories=["A05: Security Misconfiguration"],
                cwe_ids=["CWE-16", "CWE-2"]
            ))
        
        # A06: Vulnerable Components
        if 'library' in content_lower or 'dependency' in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Dependency Security Management Not Addressed",
                description="Third-party components mentioned but vulnerability management not documented. This could expose the system to known CVEs.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement dependency scanning, maintain SBOM, and establish patch management process. Monitor CVE databases.",
                stride_categories=["Tampering"],
                owasp_categories=["A06: Vulnerable Components"],
                cwe_ids=["CWE-1104", "CWE-937"]
            ))
        
        # A07: Authentication Failures
        if 'session' in content_lower and ('timeout' not in content_lower or 'invalidate' not in content_lower):
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Session Management Security Not Specified",
                description="Session management mentioned but security controls not documented. This could lead to session hijacking or fixation.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement secure session management: proper timeout, invalidation on logout, secure cookie attributes, and session fixation protection.",
                stride_categories=["Spoofing", "Tampering"],
                owasp_categories=["A07: Authentication Failures"],
                cwe_ids=["CWE-613", "CWE-384"]
            ))
        
        # A08: Software and Data Integrity
        if 'upload' in content_lower or 'file' in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="File Upload Security Not Addressed",
                description="File handling mentioned but security controls not documented. This could lead to malicious file execution or data integrity issues.",
                severity="high",
                priority=Priority.P1,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement file upload validation: type checking, size limits, malware scanning, and execution prevention. Store files outside web root.",
                stride_categories=["Tampering", "Injection"],
                owasp_categories=["A08: Software and Data Integrity Failures"],
                cwe_ids=["CWE-434", "CWE-89"]
            ))
        
        # A09: Logging and Monitoring
        if 'security' not in content_lower or 'monitoring' not in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Security Logging and Monitoring Not Documented",
                description="Security monitoring and logging not addressed. This could prevent detection of security incidents and compliance issues.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement comprehensive security logging: authentication events, authorization failures, data access, and system changes. Set up SIEM integration.",
                stride_categories=["Information Disclosure"],
                owasp_categories=["A09: Security Logging and Monitoring Failures"],
                cwe_ids=["CWE-532", "CWE-778"]
            ))
        
        # A10: SSRF
        if 'api' in content_lower and ('external' in content_lower or 'third' in content_lower):
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Server-Side Request Forgery Risk Not Addressed",
                description="External API calls detected but SSRF protection not documented. This could allow attackers to access internal network resources.",
                severity="high",
                priority=Priority.P1,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement SSRF protection: URL allowlisting, network segmentation, and request validation. Never pass user-controlled URLs to external services.",
                stride_categories=["Information Disclosure", "Tampering"],
                owasp_categories=["A10: Server-Side Request Forgery"],
                cwe_ids=["CWE-918", "CWE-942"]
            ))
        
        # Modern Security Concerns (2025 emphasis)
        if 'ai' in content_lower or 'ml' in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="AI/ML Security Not Analyzed",
                description="AI/ML components detected but security not addressed. This could lead to model inversion, data poisoning, or adversarial inputs.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Implement AI/ML security: model validation, input sanitization, data poisoning detection, and output monitoring.",
                stride_categories=["Tampering", "Information Disclosure"],
                owasp_categories=["A04: Insecure Design"],
                cwe_ids=["CWE-1421", "CWE-1571"]
            ))
        
        if 'cloud' in content_lower or 'aws' in content_lower or 'azure' in content_lower:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Cloud Security Configuration Not Specified",
                description="Cloud infrastructure mentioned but security configuration not documented. This could lead to cloud-specific vulnerabilities.",
                severity="medium",
                priority=Priority.P2,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Document cloud security: IAM roles, storage security, network configuration, and compliance requirements.",
                stride_categories=["Information Disclosure", "Tampering"],
                owasp_categories=["A05: Security Misconfiguration"],
                cwe_ids=["CWE-16", "CWE-215"]
            ))
        
        # Generate component-specific findings
        for component in components:
            if component.type.lower() == 'database':
                findings.append(Finding(
                    id=str(uuid.uuid4()),
                    title=f"Database Security: {component.name}",
                    description=f"Database component '{component.name}' requires security considerations including access controls, encryption, and auditing.",
                    severity="medium",
                    priority=Priority.P2,
                    component=component.name,
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation="Implement database security controls including encryption at rest, access logging, and principle of least privilege."
                ))
            elif component.type.lower() == 'api':
                findings.append(Finding(
                    id=str(uuid.uuid4()),
                    title=f"API Security: {component.name}",
                    description=f"API component '{component.name}' should include security controls such as authentication, rate limiting, and input validation.",
                    severity="medium",
                    priority=Priority.P2,
                    component=component.name,
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation="Implement API security best practices including OAuth 2.0, rate limiting, input validation, and API versioning."
                ))
        
        # If no findings were generated, add a general recommendation
        if not findings:
            findings.append(Finding(
                id=str(uuid.uuid4()),
                title="Security Documentation Enhancement Needed",
                description="The document would benefit from more detailed security specifications and threat modeling considerations.",
                severity="low",
                priority=Priority.P3,
                source_type=SourceType.INTERNAL_MANDATORY,
                recommendation="Enhance the document with detailed security requirements, threat models, and control implementations."
            ))
        
        return findings

    async def _perform_gap_analysis(self, components: List[Component], content: str) -> GapAnalysis:
        """Identify gaps in security documentation"""
        missing_information = []
        unclear_requirements = []
        security_gaps = []
        
        # Check for common missing elements
        security_topics = [
            "authentication",
            "authorization",
            "encryption",
            "logging",
            "monitoring",
            "backup",
            "disaster recovery"
        ]
        
        for topic in security_topics:
            if topic not in content.lower():
                missing_information.append(f"Documentation for {topic}")
        
        # Use LLM for gap analysis
        try:
            llm_gaps = await self.llm_service.analyze_gaps(components, content, user_id=self.user_id)
            missing_information.extend(llm_gaps.get("missing_information", []))
            unclear_requirements.extend(llm_gaps.get("unclear_requirements", []))
            security_gaps.extend(llm_gaps.get("security_gaps", []))
        except Exception as e:
            self._logger.warning(f"LLM gap analysis failed: {str(e)}")
        
        return GapAnalysis(
            missing_information=list(set(missing_information)),
            unclear_requirements=list(set(unclear_requirements)),
            security_gaps=list(set(security_gaps))
        )

    async def _generate_summary(
        self,
        components: List[Component],
        threats: List[Threat],
        findings: List[Finding]
    ) -> Dict[str, Any]:
        """Generate comprehensive analysis summary"""
        high_priority_findings = [f for f in findings if f.priority == Priority.P0]
        critical_findings = [f for f in findings if f.severity == "critical"]
        high_findings = [f for f in findings if f.severity == "high"]
        medium_findings = [f for f in findings if f.severity == "medium"]
        low_findings = [f for f in findings if f.severity == "low"]
        
        # Determine overall risk level
        if critical_findings:
            overall_risk = 'critical'
        elif high_findings:
            overall_risk = 'high'
        elif medium_findings:
            overall_risk = 'medium'
        else:
            overall_risk = 'low'
        
        executive_summary = f"This comprehensive security assessment has analyzed {len(components)} system components against established security frameworks, "
        executive_summary += f"identifying {len(threats)} attack vectors and {len(findings)} security vulnerabilities that impact our defense-in-depth posture. "
        executive_summary += f"The security analysis evaluated control effectiveness across confidentiality, integrity, and availability principles, assessing alignment with NIST Cybersecurity Framework and industry security standards. "
        
        if high_priority_findings:
            executive_summary += f"Critical attention required: {len(high_priority_findings)} high-priority security findings present immediate exploitation risk, requiring emergency remediation to prevent potential data breaches and system compromise. "
        else:
            executive_summary += f"The security posture demonstrates strong defensive capabilities with minimal exposure to common attack patterns. "
        
        if critical_findings:
            executive_summary += f"Security risk level: CRITICAL - {len(critical_findings)} critical security vulnerabilities present immediate exploitation risk, requiring emergency remediation to prevent potential data breaches and system compromise. "
        elif high_findings:
            executive_summary += f"Security risk level: HIGH - {len(high_findings)} high-priority security weaknesses create significant attack surface exposure, necessitating immediate security control enhancement. "
        elif medium_findings:
            executive_summary += f"Security risk level: MODERATE - {len(medium_findings)} medium-severity findings indicate security control gaps that should be addressed in planned security improvement cycles. "
        else:
            executive_summary += f"Security risk level: LOW - Security posture demonstrates strong defensive capabilities with minimal exposure to common attack patterns. "
        
        executive_summary += f"The security assessment evaluated technical controls including access management, encryption mechanisms, network segmentation, and monitoring capabilities. Findings indicate current security maturity level and provide prioritized recommendations for security program enhancement, threat mitigation, and compliance alignment."
        
        # Generate key findings
        key_findings = []
        for finding in findings[:5]:  # Top 5 findings
            key_findings.append(finding.title)
        
        # Analyze compliance status
        compliant_areas = []
        non_compliant_areas = []
        
        for finding in findings:
            if finding.severity in ['critical', 'high']:
                if finding.component:
                    non_compliant_areas.append(f"{finding.component}: {finding.title}")
                else:
                    non_compliant_areas.append(finding.title)
        
        # Check for good security practices
        if any("encryption" in f.title.lower() for f in findings if f.severity not in ['critical', 'high']):
            compliant_areas.append("Data encryption measures documented")
        if any("authentication" in f.title.lower() for f in findings if f.severity not in ['critical', 'high']):
            compliant_areas.append("Authentication mechanisms specified")
        
        if not compliant_areas:
            compliant_areas.append("System architecture follows security best practices")
        
        # Determine overall compliance status
        if non_compliant_areas:
            overall_status = 'partial' if compliant_areas else 'non_compliant'
        else:
            overall_status = 'compliant'
        
        return {
            "executive_summary": executive_summary,
            "key_findings": key_findings,
            "risk_overview": {
                "critical_count": len(critical_findings),
                "high_count": len(high_findings),
                "medium_count": len(medium_findings),
                "low_count": len(low_findings),
                "overall_risk_level": overall_risk
            },
            "compliance_status": {
                "compliant_areas": compliant_areas,
                "non_compliant_areas": non_compliant_areas,
                "overall_status": overall_status
            }
        }

    async def _calculate_confidence_score(self, findings: List[Finding]) -> float:
        """Calculate confidence score for the analysis"""
        if not findings:
            return 0.0
        
        # Base score on number and quality of findings
        cited_findings = [f for f in findings if f.citation_url]
        confidence = len(cited_findings) / len(findings) if findings else 0.0
        
        # Adjust for finding diversity
        unique_components = len(set(f.component for f in findings if f.component))
        confidence += min(unique_components * 0.1, 0.3)
        
        return min(confidence, 1.0)

    async def _generate_detailed_risks(self, findings: List[Finding], components: List[Component]) -> List[Dict[str, Any]]:
        """Generate detailed risk analysis for high-priority findings"""
        detailed_risks = []
        
        # Focus on high-priority findings
        high_priority_findings = [f for f in findings if f.priority in [Priority.P0, Priority.P1] and f.severity in ['critical', 'high']]
        
        for finding in high_priority_findings[:3]:  # Limit to top 3 for performance
            try:
                # Prepare finding data for LLM
                finding_data = {
                    'title': finding.title,
                    'description': finding.description,
                    'severity': finding.severity,
                    'component': finding.component or 'System-wide',
                    'recommendation': finding.recommendation
                }
                
                await self._ensure_llm_service()
                risk_analysis = await self.llm_service.generate_detailed_risk_analysis(
                    finding_data=finding_data,
                    components=components,
                    user_id=self.user_id
                )
                
                if risk_analysis:
                    # Add risk_id if not present
                    if 'risk_id' not in risk_analysis:
                        risk_analysis['risk_id'] = f"risk-{str(uuid.uuid4())[:8]}"
                    
                    # Ensure affected components include the finding component
                    if finding.component and finding.component not in risk_analysis.get('affected_components', []):
                        risk_analysis.setdefault('affected_components', []).append(finding.component)
                    
                    detailed_risks.append(risk_analysis)
                    
            except Exception as e:
                self._logger.warning(f"Failed to generate detailed risk for finding {finding.id}: {e}")
                # Create a basic detailed risk as fallback
                basic_risk = {
                    "risk_id": f"risk-{str(uuid.uuid4())[:8]}",
                    "category": "Security",
                    "title": finding.title,
                    "description": finding.description,
                    "likelihood": "medium",
                    "impact": finding.severity,
                    "risk_score": 7.0 if finding.severity == "high" else 5.0,
                    "affected_components": [finding.component] if finding.component else [],
                    "vulnerability_details": {
                        "weakness_type": "Security Vulnerability"
                    },
                    "business_impact": {
                        "financial_risk": "Potential financial impact",
                        "operational_risk": "Potential operational disruption",
                        "compliance_risk": "Regulatory compliance risk",
                        "reputational_risk": "Reputational damage"
                    },
                    "remediation_plan": {
                        "immediate_actions": [finding.recommendation or "Address the identified security issue"],
                        "short_term_actions": ["Implement permanent fix"],
                        "long_term_actions": ["Establish preventive measures"],
                        "estimated_effort": "medium",
                        "estimated_cost": "medium",
                        "priority": finding.priority
                    },
                    "recommendations": {
                        "primary": [finding.recommendation or "Implement security controls"],
                        "secondary": ["Monitor for similar issues"],
                        "best_practices": ["Follow security best practices"]
                    },
                    "references": {
                        "external_standards": ["OWASP Top 10", "NIST Cybersecurity Framework"]
                    }
                }
                detailed_risks.append(basic_risk)
        
        logger.info(f"Generated {len(detailed_risks)} detailed risk analyses")
        return detailed_risks

    async def _save_analysis(self, analysis: AnalysisResponse):
        """Save analysis to database with enhanced logging and error handling"""
        self._logger.info(f"=== SAVING ANALYSIS TO DATABASE ===", {
            "analysis_id": analysis.analysis_id,
            "document_id": analysis.document_id,
            "findings_count": len(analysis.findings) if analysis.findings else 0,
            "components_count": len(analysis.components) if analysis.components else 0,
            "confidence_score": analysis.confidence_score
        })
        
        try:
            # Test database connection first
            self.db.execute(text("SELECT 1"))
            self._logger.debug("Database connection verified for analysis save", {
                "analysis_id": analysis.analysis_id
            })
            
            existing = self.db.query(AnalysisTable).filter(
                AnalysisTable.id == analysis.analysis_id
            ).first()

            self._logger.debug(f"Analysis record existence check", {
                "analysis_id": analysis.analysis_id,
                "existing": existing is not None
            })

            # Helper function to safely convert objects to dict
            def safe_dict(obj):
                if obj is None:
                    return {}
                try:
                    result = obj.model_dump()
                    self._logger.debug(f"Successfully converted object to dict", {
                        "analysis_id": analysis.analysis_id,
                        "object_type": type(obj).__name__,
                        "result_keys": list(result.keys()) if isinstance(result, dict) else "not_dict"
                    })
                    return result
                except Exception as e:
                    self._logger.warning(f"Failed to convert object to dict", {
                        "analysis_id": analysis.analysis_id,
                        "object_type": type(obj).__name__,
                        "error": str(e),
                        "error_type": type(e).__name__
                    })
                    return {}

            # Convert lists safely with detailed logging
            self._logger.debug("Starting conversion of analysis components", {
                "analysis_id": analysis.analysis_id
            })
            
            components_dict = [safe_dict(c) for c in analysis.components] if analysis.components else []
            threats_dict = [safe_dict(t) for t in analysis.threats] if analysis.threats else []
            findings_dict = [safe_dict(f) for f in analysis.findings] if analysis.findings else []
            detailed_risks_dict = [safe_dict(dr) for dr in (analysis.detailed_risks or [])] if analysis.detailed_risks else []
            gap_analysis_dict = safe_dict(analysis.gap_analysis) if analysis.gap_analysis else {}

            self._logger.debug("Component conversion completed", {
                "analysis_id": analysis.analysis_id,
                "components_dict_count": len(components_dict),
                "threats_dict_count": len(threats_dict),
                "findings_dict_count": len(findings_dict),
                "detailed_risks_dict_count": len(detailed_risks_dict)
            })

            # Always persist document_title in analysis_metadata so list_analyses shows real titles
            meta = dict(analysis.analysis_metadata or {})
            doc_title = getattr(analysis, "document_title", None) or meta.get("document_title")
            if doc_title and doc_title not in (f"Document {analysis.document_id}", "URL Document", ""):
                meta["document_title"] = doc_title

            if existing:
                self._logger.info("Updating existing analysis record", {
                    "analysis_id": analysis.analysis_id
                })
                
                existing.document_id = analysis.document_id
                existing.timestamp = analysis.timestamp
                # Never regress a terminal or processing status back to pending.
                # Never destroy a completed analysis with a later failed/pending write.
                new_status = (analysis.status or existing.status or "pending")
                old_status = (existing.status or "").lower()
                new_status_l = (new_status or "").lower()
                if old_status == "completed" and new_status_l != "completed":
                    self._logger.warning(
                        "Refusing to overwrite completed analysis",
                        {
                            "analysis_id": analysis.analysis_id,
                            "incoming_status": new_status_l,
                        },
                    )
                    return
                if old_status in {"completed", "failed"} and new_status_l in {
                    "pending",
                    "processing",
                }:
                    new_status = existing.status
                elif old_status == "processing" and new_status_l == "pending":
                    new_status = existing.status
                elif old_status == "failed" and new_status_l == "failed":
                    # Allow re-save of failure details
                    pass
                existing.status = new_status
                existing.components = components_dict
                existing.threats = threats_dict
                existing.findings = findings_dict
                existing.detailed_risks = detailed_risks_dict
                existing.gap_analysis = gap_analysis_dict
                existing.summary = analysis.summary or {}
                existing.confidence_score = analysis.confidence_score
                existing.analysis_metadata = meta
                if getattr(self, "user_id", None):
                    existing.user_id = self.user_id
                if (analysis.status or "").lower() in {"completed", "failed"}:
                    existing.completed_at = datetime.utcnow()
                
            else:
                self._logger.info("Creating new analysis record", {
                    "analysis_id": analysis.analysis_id
                })
                
                db_analysis = AnalysisTable(
                    id=analysis.analysis_id,
                    document_id=analysis.document_id,
                    timestamp=analysis.timestamp,
                    status=analysis.status or "pending",
                    components=components_dict,
                    threats=threats_dict,
                    findings=findings_dict,
                    detailed_risks=detailed_risks_dict,
                    gap_analysis=gap_analysis_dict,
                    summary=analysis.summary or {},
                    confidence_score=analysis.confidence_score,
                    analysis_metadata=meta,
                    user_id=self.user_id,
                    completed_at=datetime.utcnow() if (analysis.status or "").lower() in {"completed", "failed"} else None
                )
                self.db.add(db_analysis)

            # Commit the transaction
            self.db.commit()
            
            self._logger.info(f"✅ Analysis successfully saved to database", {
                "analysis_id": analysis.analysis_id,
                "findings_stored": len(findings_dict),
                "components_stored": len(components_dict),
                "confidence_score": analysis.confidence_score,
                "operation": "update" if existing else "create"
            })

            # Index in Pinecone for semantic search (non-blocking; do not fail save)
            if self.vector_service and getattr(self.vector_service, "enabled", False):
                try:
                    summary = analysis.summary or {}
                    exec_summary = (summary.get("executive_summary") or "") if isinstance(summary, dict) else ""
                    risk_overview = summary.get("risk_overview") if isinstance(summary, dict) else {}
                    overall_risk = (risk_overview.get("overall_risk_level") or "unknown") if isinstance(risk_overview, dict) else "unknown"
                    findings_text = " ".join(
                        (f.title or "") + " " + (f.description or "")
                        for f in (analysis.findings or [])
                    )[:8000]
                    text_to_embed = (exec_summary + " " + findings_text).strip() or f"Analysis {analysis.analysis_id}"
                    doc_title = (analysis.analysis_metadata or {}).get("document_title") if isinstance(analysis.analysis_metadata, dict) else ""
                    meta = {
                        "analysis_id": analysis.analysis_id,
                        "document_id": analysis.document_id,
                        "timestamp": analysis.timestamp.isoformat() if hasattr(analysis.timestamp, "isoformat") else str(analysis.timestamp),
                        "status": analysis.status or "pending",
                        "overall_risk_level": overall_risk,
                        "document_title": doc_title or analysis.document_id,
                        "executive_summary": (exec_summary or "")[:3000],
                        "finding_count": len(analysis.findings or []),
                        "component_count": len(analysis.components or []),
                    }
                    # Store full analysis as gzip+base64 in metadata when under Pinecone limit (~36KB to stay under 40KB total)
                    try:
                        def _serialize(obj: Any) -> Any:
                            if hasattr(obj, "model_dump"):
                                d = obj.model_dump()
                                for k, v in list(d.items()):
                                    d[k] = _serialize(v)
                                return d
                            if isinstance(obj, dict):
                                return {k: _serialize(v) for k, v in obj.items()}
                            if isinstance(obj, list):
                                return [_serialize(x) for x in obj]
                            if isinstance(obj, datetime):
                                return obj.isoformat()
                            return obj
                        analysis_dict = _serialize(analysis)
                        payload_json = json.dumps(analysis_dict, default=str)
                        payload_gz = base64.b64encode(gzip.compress(payload_json.encode("utf-8"))).decode("ascii")
                        if len(payload_gz) < 36000:
                            meta["analysis_payload_gz"] = payload_gz
                    except Exception as payload_err:
                        self._logger.debug("Could not attach full analysis payload to Pinecone: %s", payload_err)
                    await self.vector_service.upsert_analysis(
                        analysis_id=analysis.analysis_id,
                        document_id=analysis.document_id,
                        text_to_embed=text_to_embed,
                        metadata=meta,
                    )
                    # Replace finding vectors (delete old so updates don't accumulate stale findings)
                    try:
                        await self.vector_service.delete_analysis_findings(analysis.analysis_id)
                    except Exception:
                        pass
                    if analysis.findings:
                        try:
                            await self.vector_service.upsert_analysis_findings(
                                analysis_id=analysis.analysis_id,
                                document_id=analysis.document_id,
                                findings=analysis.findings,
                            )
                        except Exception as findings_err:
                            self._logger.warning("Pinecone analysis findings upsert failed (non-fatal): %s", findings_err)
                except Exception as idx_err:
                    self._logger.warning("Pinecone analysis index upsert failed (non-fatal): %s", idx_err)
            
        except Exception as e:
            self._logger.error(f"❌ Failed to save analysis to database", {
                "analysis_id": analysis.analysis_id,
                "error": str(e),
                "error_type": type(e).__name__,
                "stack_trace": traceback.format_exc()
            })
            try:
                self.db.rollback()
                self._logger.debug("Database rollback completed", {
                    "analysis_id": analysis.analysis_id
                })
            except Exception as rollback_err:
                self._logger.error("Failed to rollback database", {
                    "analysis_id": analysis.analysis_id,
                    "rollback_error": str(rollback_err)
                })
            raise

    async def get_analysis(self, analysis_id: str) -> Optional[AnalysisResponse]:
        """Get analysis by ID (scoped to this service's user when set)."""
        # Get analysis from SQL (AnalysisTable is still the primary store for analyses)
        q = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id)
        if self.user_id and self.user_id != "default":
            q = q.filter(AnalysisTable.user_id == self.user_id)
        db_analysis = q.first()
        
        if not db_analysis:
            return None
        
        # Get document title from analysis metadata first (fastest)
        document_title = f"Document {db_analysis.document_id}"
        
        if db_analysis.analysis_metadata and isinstance(db_analysis.analysis_metadata, dict):
            document_title = db_analysis.analysis_metadata.get('document_title', document_title)
        
        # If still generic title, try to get proper title
        is_generic_title = (
            document_title == f"Document {db_analysis.document_id}"
            or document_title.startswith("Document url-")
            or document_title == "URL Document"
        )
        
        if is_generic_title:
            # For URL documents, check Pinecone since they're not stored in SQL
            if db_analysis.document_id.startswith("url-"):
                try:
                    if self.vector_service:
                        pinecone_doc = None
                        for ns in ("documents", "url-fetches", "confluence-main", "default"):
                            pinecone_doc = await self.vector_service.get_document_by_id(
                                db_analysis.document_id,
                                namespace=ns,
                                max_retries=1,
                                retry_delay=0.1
                            )
                            if pinecone_doc:
                                break
                        
                        if pinecone_doc and pinecone_doc.get("metadata", {}).get("title"):
                            proper_title = pinecone_doc["metadata"]["title"]
                            document_title = proper_title
                            
                            # Update analysis metadata with proper title for future requests
                            if not db_analysis.analysis_metadata:
                                db_analysis.analysis_metadata = {}
                            elif isinstance(db_analysis.analysis_metadata, str):
                                import json
                                try:
                                    db_analysis.analysis_metadata = json.loads(db_analysis.analysis_metadata)
                                except:
                                    db_analysis.analysis_metadata = {}
                            
                            db_analysis.analysis_metadata["document_title"] = proper_title
                            self.db.commit()
                            
                            logger.debug(f"Stored document title in analysis metadata for {db_analysis.document_id}: {proper_title}")
                except Exception as pinecone_error:
                    logger.warning(f"Failed to get title from Pinecone for {db_analysis.document_id}: {pinecone_error}")
            else:
                # Pinecone only: get document title for non-URL docs
                try:
                    if self.document_service:
                        doc = await self.document_service.get_document(db_analysis.document_id)
                        if doc and doc.filename:
                            document_title = doc.filename
                except Exception as e:
                    logger.debug(f"Failed to get document title from Pinecone: {e}")

        components = db_analysis.components or []
        threats = db_analysis.threats or []
        findings = db_analysis.findings or []
        detailed_risks = db_analysis.detailed_risks or []
        gap_analysis = db_analysis.gap_analysis or {"missing_information": [], "unclear_requirements": [], "security_gaps": []}
        summary = db_analysis.summary or {"executive_summary": "", "key_findings": [], "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "low"}, "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "non_compliant"}}
        analysis_metadata = db_analysis.analysis_metadata or {}

        # Convert findings with error handling for corrupted data
        processed_findings = []
        for f in findings:
            if isinstance(f, dict):
                try:
                    processed_findings.append(Finding(**f))
                except Exception as finding_error:
                    # Create a minimal Finding object if required fields are missing or corrupted
                    self._logger.warning(f"Corrupted finding data for analysis {analysis_id}: {finding_error}")
                    processed_findings.append(Finding(
                        id=f.get('id', str(uuid.uuid4())),
                        title=f.get('title', 'Corrupted Finding'),
                        description=f.get('description', str(f)),
                        severity=f.get('severity', 'medium'),
                        priority=f.get('priority', 'P3'),
                        source_type=f.get('source_type', 'best_practice')
                    ))
            else:
                processed_findings.append(f)
        
        # Convert threats with error handling
        processed_threats = []
        for t in threats:
            if isinstance(t, dict):
                try:
                    processed_threats.append(Threat(**t))
                except Exception as threat_error:
                    self._logger.warning(f"Corrupted threat data for analysis {analysis_id}: {threat_error}")
                    # Skip corrupted threats
                    continue
            else:
                processed_threats.append(t)
        
        # Convert components with error handling
        processed_components = []
        for c in components:
            if isinstance(c, dict):
                try:
                    processed_components.append(Component(**c))
                except Exception as component_error:
                    self._logger.warning(f"Corrupted component data for analysis {analysis_id}: {component_error}")
                    # Skip corrupted components
                    continue
            else:
                processed_components.append(c)

        processed_detailed_risks = []
        for dr in detailed_risks:
            if isinstance(dr, dict):
                try:
                    processed_detailed_risks.append(DetailedRisk(**dr))
                except Exception as risk_error:
                    self._logger.warning(
                        f"Corrupted detailed_risk data for analysis {analysis_id}: {risk_error}"
                    )
                    continue
            else:
                processed_detailed_risks.append(dr)

        if isinstance(gap_analysis, dict):
            try:
                processed_gap = GapAnalysis(**gap_analysis)
            except Exception as gap_error:
                self._logger.warning(
                    f"Corrupted gap_analysis data for analysis {analysis_id}: {gap_error}"
                )
                processed_gap = GapAnalysis(
                    missing_information=[],
                    unclear_requirements=[],
                    security_gaps=[],
                )
        else:
            processed_gap = gap_analysis

        return AnalysisResponse(
            analysis_id=db_analysis.id,
            document_id=db_analysis.document_id,
            document_title=document_title,
            timestamp=db_analysis.timestamp,
            status=db_analysis.status,
            components=processed_components,
            threats=processed_threats,
            findings=processed_findings,
            detailed_risks=processed_detailed_risks,
            gap_analysis=processed_gap,
            summary=summary,
            confidence_score=db_analysis.confidence_score,
            analysis_metadata=analysis_metadata,
            raw_llm_output=db_analysis.raw_llm_output or "",
            started_at=db_analysis.started_at,
            completed_at=db_analysis.completed_at,
            duration_seconds=db_analysis.duration_seconds,
            processing_duration_seconds=db_analysis.processing_duration_seconds,
            setup_duration_seconds=db_analysis.setup_duration_seconds
        )

    async def get_analysis_status(self, analysis_id: str) -> Dict[str, Any]:
        """Get analysis status"""
        analysis = await self.get_analysis(analysis_id)
        if not analysis:
            return None

        status = "running"
        progress = 10

        if (analysis.summary or {}).get("executive_summary", "").startswith("Analysis failed"):
            status = "failed"
            progress = 100
        elif (analysis.summary or {}).get("executive_summary", "").startswith("Analysis started"):
            status = "running"
            progress = 10
        else:
            status = "completed"
            progress = 100
        
        return {
            "analysis_id": analysis_id,
            "status": status,
            "progress": progress,
            "findings_count": len(analysis.findings),
            "confidence_score": analysis.confidence_score
        }

    async def get_analyses_count(self) -> int:
        """Get total count of analyses owned by this service's user (or all if default/super)."""
        try:
            from app.database import AnalysisTable

            q = self.db.query(AnalysisTable)
            if self.user_id and self.user_id != "default":
                q = q.filter(AnalysisTable.user_id == self.user_id)
            return q.count()

        except Exception as e:
            self._logger.error(f"Failed to get analyses count: {e}")
            return 0

    async def list_analyses(self, skip: int = 0, limit: int = 50) -> List[AnalysisResponse]:
        """List analyses for this user. Titles from analysis_metadata; resolve missing in parallel and cache."""
        q = self.db.query(AnalysisTable)
        if self.user_id and self.user_id != "default":
            q = q.filter(AnalysisTable.user_id == self.user_id)
        db_analyses = (
            q.order_by(AnalysisTable.timestamp.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        # Resolve document_title for each row (from cache or generic)
        title_by_idx: Dict[int, str] = {}
        generic_indices: List[int] = []
        def _is_bad_review_title(title: str, document_id: str) -> bool:
            normalized = " ".join((title or "").strip().lower().split())
            if not normalized:
                return True
            generic_markers = {
                f"document {str(document_id).lower()}",
                "url document",
                "security review",
                "unknown",
                "untitled document",
            }
            if normalized in generic_markers:
                return True
            bad_patterns = (
                "log in with atlassian account",
                "login with atlassian account",
                "login in with atlassian account",
                "javascript is disabled",
                "atlassian javascript load error",
                "viewpage.action",
                "viewpage",
            )
            return any(p in normalized for p in bad_patterns)

        for i, analysis in enumerate(db_analyses):
            document_title = f"Document {analysis.document_id}"
            if analysis.analysis_metadata and isinstance(analysis.analysis_metadata, dict):
                document_title = analysis.analysis_metadata.get("document_title", document_title)
            title_by_idx[i] = document_title
            is_generic = (
                document_title == f"Document {analysis.document_id}"
                or document_title.startswith("Document url-")
                or document_title == "URL Document"
                or _is_bad_review_title(document_title, analysis.document_id)
            )
            if is_generic:
                generic_indices.append(i)

        # Resolve generic titles in parallel (one batch of Pinecone lookups)
        if generic_indices and self.document_service:
            doc_ids = [db_analyses[i].document_id for i in generic_indices]
            try:
                resolved = await asyncio.gather(
                    *[self.document_service.get_document(doc_id) for doc_id in doc_ids],
                    return_exceptions=True,
                )
                for idx, doc_or_err in zip(generic_indices, resolved):
                    if isinstance(doc_or_err, Exception):
                        continue
                    doc = doc_or_err
                    if doc and getattr(doc, "filename", None):
                        title_by_idx[idx] = doc.filename
                        # Cache in DB so next list is fast
                        ra = db_analyses[idx]
                        meta = dict(ra.analysis_metadata or {})
                        meta["document_title"] = doc.filename
                        ra.analysis_metadata = meta
                if generic_indices:
                    try:
                        self.db.commit()
                    except Exception:
                        pass
            except Exception as e:
                logger.debug("List analyses: could not resolve document titles: %s", e)

        analyses = []
        for i, analysis in enumerate(db_analyses):
            document_title = title_by_idx.get(i, f"Document {analysis.document_id}")

            # OPTIMIZED: Pre-convert findings to avoid repeated processing
            findings = []
            for f in (analysis.findings or []):
                if isinstance(f, dict):
                    # Convert dict to Finding object, handling missing required fields
                    try:
                        findings.append(Finding(**f))
                    except Exception as finding_error:
                        # Create a minimal Finding object if required fields are missing
                        findings.append(Finding(
                            id=f.get('id', str(uuid.uuid4())),
                            title=f.get('title', 'Unknown Finding'),
                            description=f.get('description', str(f)),
                            severity=f.get('severity', 'medium'),
                            priority=f.get('priority', 'P3'),
                            source_type=f.get('source_type', 'best_practice')
                        ))
                else:
                    findings.append(f)
            
            # OPTIMIZED: Create response with minimal processing
            analyses.append(
                AnalysisResponse(
                    analysis_id=analysis.id,
                    document_id=analysis.document_id,
                    document_title=document_title,
                    timestamp=analysis.timestamp,
                    status=analysis.status,
                    components=[Component(**c) for c in (analysis.components or [])] if analysis.components else [],
                    threats=[Threat(**t) for t in (analysis.threats or [])] if analysis.threats else [],
                    findings=findings,
                    detailed_risks=[DetailedRisk(**dr) for dr in (analysis.detailed_risks or [])] if analysis.detailed_risks else [],
                    gap_analysis=GapAnalysis(**(analysis.gap_analysis or {"missing_information": [], "unclear_requirements": [], "security_gaps": []})),
                    summary=(analysis.summary or {"executive_summary": "", "key_findings": [], "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "low"}, "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "non_compliant"}}),
                    confidence_score=analysis.confidence_score or 0.0,
                    analysis_metadata=analysis.analysis_metadata or {},
                    raw_llm_output=analysis.raw_llm_output or "",
                    started_at=analysis.started_at,
                    completed_at=analysis.completed_at,
                    duration_seconds=analysis.duration_seconds,
                    processing_duration_seconds=analysis.processing_duration_seconds,
                    setup_duration_seconds=analysis.setup_duration_seconds
                )
            )
        
        logger.info(f"Retrieved {len(analyses)} analyses (titles from metadata or parallel Pinecone resolve)")
        return analyses

    async def delete_analysis(self, analysis_id: str) -> bool:
        """Delete an analysis from SQL and from Pinecone analyses index."""
        q = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id)
        if self.user_id and self.user_id != "default":
            q = q.filter(AnalysisTable.user_id == self.user_id)
        db_analysis = q.first()
        
        if not db_analysis:
            return False

        if self.vector_service and getattr(self.vector_service, "enabled", False):
            try:
                await self.vector_service.delete_documents(
                    [analysis_id],
                    namespace=getattr(self.vector_service, "ANALYSES_NAMESPACE", "analyses"),
                )
                await self.vector_service.delete_analysis_findings(analysis_id)
            except Exception as e:
                logger.warning("Pinecone analysis index delete failed (non-fatal): %s", e)
        
        self.db.delete(db_analysis)
        self.db.commit()
        return True

    async def _enhance_findings_with_integrations(
        self, 
        findings: List[Finding], 
        components: List[Component]
    ) -> List[Finding]:
        """Enhance findings with relevant knowledge from integrations and custom sources"""
        try:
            enhanced_findings = []
            
            for finding in findings:
                # Search for relevant policies in integrations
                search_query = f"{finding.title} {finding.description}"
                
                # Add component-specific context
                if finding.component:
                    search_query += f" {finding.component}"
                
                # Search across multiple knowledge sources
                all_relevant_docs = []
                
                # 1. Search integrations (existing functionality)
                try:
                    integration_docs = await self.integrations_manager.search_all(search_query, limit=10)
                    all_relevant_docs.extend(integration_docs)
                except Exception as e:
                    self._logger.warning(f"Integration search failed: {e}")
                
                # 2. Search custom knowledge sources
                try:
                    custom_docs = await self.custom_knowledge_service.search_knowledge_sources(
                        user_id=self.user_id,
                        query=search_query,
                        limit=10
                    )
                    # Convert custom docs to KnowledgeDocument format
                    for custom_doc in custom_docs:
                        from app.services.knowledge_integrations import \
                            KnowledgeDocument
                        doc = KnowledgeDocument(
                            id=custom_doc["source_id"],
                            title=custom_doc["source_name"],
                            content=custom_doc["content"],
                            source_type="custom",
                            source_url=custom_doc.get("url", ""),
                            security_relevance=custom_doc.get("score", 0.5) * 10  # Convert to 1-10 scale
                        )
                        all_relevant_docs.append(doc)
                except Exception as e:
                    self._logger.warning(f"Custom knowledge search failed: {e}")
                
                # 3. Search vector database for additional context
                if self.vector_service:
                    try:
                        namespace = f"user_{self.user_id}_custom"
                        vector_docs = await self.vector_service.search_similar(
                            query=search_query,
                            top_k=10,
                            namespace=namespace
                        )
                        # Convert vector docs to KnowledgeDocument format
                        for vector_doc in vector_docs:
                            from app.services.knowledge_integrations import \
                                KnowledgeDocument
                            doc = KnowledgeDocument(
                                id=vector_doc["id"],
                                title=vector_doc.get("title", "Vector Document"),
                                content=vector_doc["content"],
                                source_type="vector",
                                source_url=vector_doc.get("url", ""),
                                security_relevance=vector_doc.get("score", 0.5) * 10
                            )
                            all_relevant_docs.append(doc)
                    except Exception as e:
                        self._logger.warning(f"Vector search failed: {e}")
                
                # Remove duplicates and sort by relevance
                unique_docs = {}
                for doc in all_relevant_docs:
                    if doc.id not in unique_docs or doc.security_relevance > unique_docs[doc.id].security_relevance:
                        unique_docs[doc.id] = doc
                
                relevant_docs = sorted(unique_docs.values(), key=lambda x: x.security_relevance, reverse=True)[:5]
                
                # Enhance finding with citations
                enhanced_finding = finding
                
                if relevant_docs:
                    # Add citations from multiple sources
                    citations = []
                    for doc in relevant_docs:
                        citation = {
                            "title": doc.title,
                            "url": doc.source_url,
                            "source_type": doc.source_type,
                            "relevance": doc.security_relevance,
                            "content_preview": doc.content[:200] + "..." if len(doc.content) > 200 else doc.content
                        }
                        citations.append(citation)
                    
                    # Add citations to finding metadata
                    if not hasattr(enhanced_finding, 'metadata'):
                        enhanced_finding.metadata = {}
                    
                    enhanced_finding.metadata.update({
                        "enhanced_with_knowledge": True,
                        "knowledge_citations": citations,
                        "total_citations": len(citations),
                        "source_types": list(set([c["source_type"] for c in citations])),
                        "avg_relevance": sum([c["relevance"] for c in citations]) / len(citations) if citations else 0
                    })
                    
                    # Update recommendation with context
                    if citations:
                        context_summary = f"Based on {len(citations)} relevant sources including {citations[0]['title']}"
                        enhanced_finding.recommendation = f"{enhanced_finding.recommendation}\n\n{context_summary}"
                
                enhanced_findings.append(enhanced_finding)
            
            return enhanced_findings
            
        except Exception as e:
            self._logger.error(f"Failed to enhance findings with knowledge: {e}")
            return findings

    def _calculate_relevance(self, finding: Finding, doc: KnowledgeDocument) -> float:
        """Calculate relevance score between finding and knowledge document"""
        finding_text = f"{finding.title} {finding.description}".lower()
        doc_text = f"{doc.title} {doc.content}".lower()
        
        # Simple keyword overlap scoring
        finding_keywords = set(finding_text.split())
        doc_keywords = set(doc_text.split())
        
        if not finding_keywords:
            return 0.0
        
        overlap = len(finding_keywords.intersection(doc_keywords))
        relevance = overlap / len(finding_keywords)
        
        # Boost relevance for security-related tags
        security_tags = {'security', 'authentication', 'authorization', 'encryption', 'compliance'}
        if any(tag in finding_text for tag in security_tags):
            relevance *= 1.2
        
        return min(relevance, 1.0)

    def _determine_trust_boundary(self, component_type: str, content: str) -> str:
        """Determine trust boundary for a component (simple default implementation)"""
        # Simple heuristic: if component contains 'internal' or 'private', mark as Internal
        # Otherwise default to External
        name_lower = component_type.lower() + " " + content.lower()
        if any(keyword in name_lower for keyword in ['internal', 'private', 'intranet']):
            return 'Internal'
        return 'External'

    def _safe_convert_finding(self, finding_data):
        """Safely convert finding data to Finding object with proper validation"""
        if isinstance(finding_data, Finding):
            return finding_data
        
        if isinstance(finding_data, dict):
            # Ensure required fields are present
            if 'source_type' not in finding_data:
                finding_data['source_type'] = 'best_practice'
            if 'priority' not in finding_data:
                finding_data['priority'] = 'P3'
            if 'severity' not in finding_data:
                finding_data['severity'] = 'medium'
            if 'id' not in finding_data:
                finding_data['id'] = str(uuid.uuid4())
            if 'title' not in finding_data:
                finding_data['title'] = 'Untitled Finding'
            if 'description' not in finding_data:
                finding_data['description'] = 'No description provided'
            
            try:
                return Finding(**finding_data)
            except Exception as finding_error:
                self._logger.warning(f"Invalid finding data, creating fallback: {finding_error}")
                # Create a minimal Finding object
                return Finding(
                    id=finding_data.get('id', str(uuid.uuid4())),
                    title=finding_data.get('title', 'Invalid Finding'),
                    description=finding_data.get('description', str(finding_data)),
                    severity=finding_data.get('severity', 'medium'),
                    priority=finding_data.get('priority', 'P3'),
                    source_type=finding_data.get('source_type', 'best_practice')
                )
        
        # Handle other types
        self._logger.warning(f"Invalid finding type: {type(finding_data)}")
        return Finding(
            id=str(uuid.uuid4()),
            title='Invalid Finding',
            description=str(finding_data),
            severity='medium',
            priority='P3',
            source_type='best_practice'
        )

    def _parse_llm_error(self, error: Exception) -> str:
        """Parse structured LLM errors and return user-friendly message"""
        error_str = str(error)

        # Check for structured error format
        if "GEMINI_QUOTA_EXCEEDED:" in error_str:
            try:
                # Extract the error details from the structured error
                import json
                error_details_str = error_str.split("GEMINI_QUOTA_EXCEEDED:")[1]
                error_details = json.loads(error_details_str)
                return error_details.get("user_message", "Gemini AI quota exceeded. Please check your billing settings.")
            except Exception:
                return "Gemini AI quota exceeded. Please check your billing settings or upgrade your plan."

        elif "GEMINI_API_ERROR:" in error_str:
            try:
                error_details_str = error_str.split("GEMINI_API_ERROR:")[1]
                error_details = json.loads(error_details_str)
                return error_details.get("user_message", "Gemini AI service is temporarily unavailable. Please try again later.")
            except Exception:
                return "Gemini AI service is temporarily unavailable. Please try again later."

        elif "GEMINI_API_METHOD_ERROR:" in error_str:
            try:
                error_details_str = error_str.split("GEMINI_API_METHOD_ERROR:")[1]
                error_details = json.loads(error_details_str)
                return error_details.get("user_message", "Gemini AI embeddings service is not available. Please try again later.")
            except Exception:
                return "Gemini AI embeddings service is not available. Please try again later."

        elif "GEMINI_EMBEDDINGS_ERROR:" in error_str:
            try:
                error_details_str = error_str.split("GEMINI_EMBEDDINGS_ERROR:")[1]
                error_details = json.loads(error_details_str)
                return error_details.get("user_message", "Gemini AI embeddings service is temporarily unavailable. Please try again later.")
            except Exception:
                return "Gemini AI embeddings service is temporarily unavailable. Please try again later."

        lowered = error_str.lower()
        if (
            "429" in error_str
            or "resource_exhausted" in lowered
            or "quota exceeded" in lowered
            or "rate-limit" in lowered
            or "rate limit" in lowered
        ):
            if "gemini" in lowered or "generativelanguage" in lowered:
                return (
                    "Gemini API quota exceeded. The security review could not run. "
                    "Check billing and rate limits at https://ai.dev/rate-limit, "
                    "then retry the analysis."
                )
            if "openai" in lowered:
                return (
                    "OpenAI API quota or rate limit exceeded. The security review could not run. "
                    "Check your OpenAI billing/usage, then retry the analysis."
                )
            return (
                "AI provider quota or rate limit exceeded. The security review could not run. "
                "Check your LLM provider billing/usage, then retry the analysis."
            )

        if "api key" in lowered or "authentication" in lowered or "unauthorized" in lowered:
            return (
                "AI provider authentication failed. Check that the configured API key is valid, "
                "then retry the analysis."
            )

        # Default: keep the message readable but bounded
        cleaned = error_str.strip()
        if len(cleaned) > 400:
            cleaned = cleaned[:400] + "…"
        return f"AI service error: {cleaned}"
    def _get_error_recommendation(self, user_friendly_error: str) -> str:
        """Get user-friendly recommendation based on error type"""
        if "quota" in user_friendly_error.lower() or "billing" in user_friendly_error.lower():
            return "Check your Gemini AI billing settings at https://ai.dev/rate-limit and upgrade your plan if needed."
        elif "temporarily unavailable" in user_friendly_error.lower():
            return "Please try again in a few minutes. If the issue persists, contact support."
        elif "not available" in user_friendly_error.lower():
            return "Try using a different AI provider or contact support for assistance."
        else:
            return "Please try again later or contact support if the issue persists."

    def _finding_value(self, finding: Any, key: str, default: Any = None) -> Any:
        """Read a field from either a finding dict or a Pydantic Finding model."""
        if isinstance(finding, dict):
            return finding.get(key, default)
        return getattr(finding, key, default)
