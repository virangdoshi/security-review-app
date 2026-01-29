"""
Optimized Analysis Service with One-Shot LLM Integration

Replaces multiple LLM calls with single comprehensive analysis
"""

import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import AnalysisTable
from app.logging_config import get_request_aware_logger, log_performance
from app.models import (AnalysisResponse, Component, DetailedRisk, Finding,
                        GapAnalysis, Priority, SourceType, Threat)
from app.services.api_key_service import ApiKeyService
from app.services.custom_knowledge_service import CustomKnowledgeService
from app.services.document_service import DocumentService
from app.services.knowledge_integrations import IntegrationsManager
from app.services.optimized_llm_service import OptimizedLLMService
from app.services.pii_service import PIIService
from app.services.threat_model_mapper import ThreatModelMapper
from app.services.vector_service import VectorService
from sqlalchemy.orm import Session

logger = get_request_aware_logger(__name__)

class OptimizedAnalysisService:
    """Optimized analysis service using one-shot LLM calls"""
    
    def __init__(self, db: Session, user_id: str = "default"):
        self.db = db
        self.user_id = user_id
        self._created_at = datetime.utcnow()
        self._instance_id = id(self)
        
        logger.info("OptimizedAnalysisService initialization started", {
            'instance_id': self._instance_id,
            'user_id': user_id
        })
        
        # Initialize core services
        self.document_service = DocumentService(db)
        self.knowledge_service = None  # Skip for optimization
        self.integrations_manager = IntegrationsManager()
        self.pii_service = PIIService()
        self.custom_knowledge_service = CustomKnowledgeService()
        
        # Vector service (optional)
        self.vector_service = None
        self.image_analysis_enabled = False
        
        if os.getenv("PINECONE_API_KEY") and os.getenv("PINECONE_ENVIRONMENT"):
            try:
                self.vector_service = VectorService()
                self.image_analysis_enabled = self.vector_service.image_processor_available
                logger.debug("Vector service initialized", {
                    'image_analysis_enabled': self.image_analysis_enabled
                })
            except Exception as e:
                logger.warning("Vector service unavailable", {'error': str(e)})
        
        # LLM service (initialized on demand)
        self.llm_service = None
        self.optimized_llm_service = None
        
        logger.info("OptimizedAnalysisService initialization completed", {
            'instance_id': self._instance_id,
            'image_analysis_enabled': self.image_analysis_enabled,
            'vector_service_available': self.vector_service is not None
        })
    
    async def _ensure_llm_service(self):
        """Initialize LLM service on demand"""
        if self.llm_service:
            return
        
        try:
            # Get user's API keys
            openai_key = await ApiKeyService.get_latest_api_key(self.user_id, "openai")
            anthropic_key = await ApiKeyService.get_latest_api_key(self.user_id, "anthropic")
            
            from app.services.llm_service import LLMService
            self.llm_service = LLMService(
                user_openai_key=openai_key,
                user_anthropic_key=anthropic_key
            )
            
            # Initialize optimized service
            self.optimized_llm_service = OptimizedLLMService(self.llm_service)
            
            logger.info(f"LLM services initialized for user {self.user_id}")
            
        except Exception as e:
            logger.error(f"Failed to initialize LLM service: {e}")
            raise
    
    @log_performance("perform_optimized_analysis")
    async def perform_analysis(
        self,
        analysis_id: str,
        document_id: str,
        analysis_type: str,
        options: Dict[str, Any] = {}
    ) -> AnalysisResponse:
        """Perform optimized security analysis with minimal LLM calls"""
        start_time = datetime.utcnow()
        
        logger.info(f"Starting optimized security analysis", {
            'analysis_id': analysis_id,
            'document_id': document_id,
            'analysis_type': analysis_type
        })
        
        # Update analysis start time
        try:
            analysis_record = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
            if analysis_record:
                analysis_record.started_at = start_time
                self.db.commit()
        except Exception as e:
            logger.warning(f"Failed to update analysis start time: {e}")
        
        try:
            await self._ensure_llm_service()
            
            # Get document content
            content = await self.document_service.get_document_content(document_id)
            if not content:
                raise ValueError("Could not extract document content")
            
            logger.info(f"Document content extracted", {
                'content_length': len(content)
            })
            
            # Process images if enabled (quick processing)
            image_analysis_results = {"images_processed": 0, "image_findings": [], "security_relevant_images": 0}
            if self.image_analysis_enabled and self.vector_service:
                try:
                    # Simplified image processing
                    image_analysis_results = await self.vector_service.process_images_from_content(
                        content=content,
                        document_id=document_id,
                        confluence_client=None,
                        pinecone_index=None
                    )
                    logger.info(f"Image analysis completed", {
                        'images_processed': image_analysis_results.get('images_processed', 0)
                    })
                except Exception as e:
                    logger.warning(f"Image analysis failed: {e}")
            
            # Redact PII
            redacted_content = await self.pii_service.redact_pii(content)
            
            # Collect minimal context for one-shot analysis
            context_chunks = await self._collect_minimal_context()
            
            # PERFORM ONE-SHOT ANALYSIS - This is the key optimization
            logger.info("Starting one-shot comprehensive analysis")
            one_shot_result = await self.optimized_llm_service.perform_comprehensive_analysis(
                content=redacted_content,
                user_id=self.user_id,
                context_chunks=context_chunks
            )
            
            # Extract results from one-shot analysis
            components = one_shot_result.get("components", [])
            threats = one_shot_result.get("threats", [])
            findings = one_shot_result.get("findings", [])
            document_summary = one_shot_result.get("document_summary", {})
            raw_output = one_shot_result.get("raw_output", "")
            analysis_metadata = one_shot_result.get("analysis_metadata", {})
            
            # Add image-based findings if available
            if image_analysis_results.get('security_relevant_images', 0) > 0:
                image_findings = await self._generate_quick_image_findings(image_analysis_results)
                findings.extend(image_findings)
                logger.info(f"Added {len(image_findings)} image-based findings")
            
            # Enrich findings with threat model mappings (lightweight)
            enriched_findings = []
            for finding in findings:
                finding_dict = finding.model_dump() if hasattr(finding, 'model_dump') else finding.__dict__
                enriched_dict = ThreatModelMapper.enrich_finding(finding_dict)
                enriched_findings.append(Finding(**enriched_dict))
            
            # Generate lightweight gap analysis
            gap_analysis = await self._generate_lightweight_gap_analysis(components, redacted_content)
            
            # Generate detailed risks for high-priority findings only
            detailed_risks = await self._generate_detailed_risks_for_high_priority(enriched_findings, components)
            
            # Generate summary
            summary = await self._generate_lightweight_summary(components, threats, enriched_findings)
            if document_summary:
                summary['document_summary'] = document_summary
            
            # Calculate confidence score
            confidence_score = await self._calculate_confidence_score(enriched_findings)
            
            # Create response
            response = AnalysisResponse(
                analysis_id=analysis_id,
                document_id=document_id,
                document_title=f"Document {document_id}",
                timestamp=datetime.utcnow(),
                status="completed",
                components=components,
                threats=threats,
                findings=enriched_findings,
                detailed_risks=detailed_risks,
                gap_analysis=gap_analysis,
                summary=summary,
                confidence_score=confidence_score,
                analysis_metadata={
                    "analysis_version": "3.0.0-optimized",
                    "frameworks_used": ["STRIDE", "OWASP Top 10", "MITRE ATT&CK"],
                    "optimization": "one_shot_llm",
                    "llm_calls_required": 1,
                    "llm_calls_saved": analysis_metadata.get("llm_calls_saved", 3),
                    "image_analysis": {
                        "images_processed": image_analysis_results.get('images_processed', 0),
                        "security_relevant_images": image_analysis_results.get('security_relevant_images', 0)
                    }
                },
                raw_llm_output=raw_output
            )
            
            # Save to database
            await self._save_analysis(response)
            
            # Update duration metrics
            completed_at = datetime.utcnow()
            total_duration = (completed_at - start_time).total_seconds()
            
            try:
                analysis_record = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
                if analysis_record:
                    analysis_record.completed_at = completed_at
                    analysis_record.duration_seconds = total_duration
                    analysis_record.status = "completed"
                    self.db.commit()
                    
                    logger.info("Optimized analysis completed", {
                        'analysis_id': analysis_id,
                        'duration_seconds': total_duration,
                        'findings_count': len(enriched_findings),
                        'llm_calls_required': 1,
                        'performance_improvement': '75%+ reduction in LLM calls'
                    })
            except Exception as e:
                logger.warning(f"Failed to update completion metrics: {e}")
            
            return response
            
        except Exception as e:
            completed_at = datetime.utcnow()
            total_duration = (completed_at - start_time).total_seconds()
            
            logger.error(f"Optimized analysis failed", {
                'analysis_id': analysis_id,
                'error': str(e),
                'duration_seconds': total_duration
            })
            
            # Return error response
            error_response = AnalysisResponse(
                analysis_id=analysis_id,
                document_id=document_id,
                document_title=f"Document {document_id}",
                timestamp=datetime.utcnow(),
                status="failed",
                components=[],
                threats=[],
                findings=[Finding(
                    id=str(uuid.uuid4()),
                    title="Optimized Analysis Error",
                    description=f"Analysis failed: {str(e)}",
                    severity="high",
                    priority=Priority.P0,
                    source_type=SourceType.INTERNAL_MANDATORY
                )],
                detailed_risks=[],
                gap_analysis=GapAnalysis(
                    missing_information=[],
                    unclear_requirements=[],
                    security_gaps=[f"Analysis error: {str(e)}"]
                ),
                summary={"executive_summary": f"Analysis failed: {str(e)}"},
                confidence_score=0.0,
                analysis_metadata={"error": str(e)},
                raw_llm_output=f"Analysis failed: {str(e)}"
            )
            
            try:
                await self._save_analysis(error_response)
            except Exception as persist_err:
                logger.error(f"Failed to persist error: {persist_err}")
            
            return error_response
    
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
                    integration_docs = await self.integrations_manager.search_all(query, limit=3)
                    for doc in integration_docs:
                        context_chunks.append({
                            'source_type': 'INTERNAL_KB' if doc.source_type in ['confluence', 'custom'] else 'EXTERNAL_ASVS',
                            'title': doc.title,
                            'url': doc.source_url,
                            'content': doc.content[:400],  # Limit content for token efficiency
                            'relevance': doc.security_relevance
                        })
                except Exception as e:
                    logger.debug(f"Context search failed for '{query}': {e}")
            
            # Sort by relevance and limit
            context_chunks = sorted(context_chunks, key=lambda x: x.get('relevance', 0), reverse=True)[:8]
            
            logger.info(f"Collected {len(context_chunks)} minimal context chunks")
            
        except Exception as e:
            logger.warning(f"Context collection failed: {e}")
        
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
            logger.error(f"Error generating image findings: {e}")
        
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
    
    async def _save_analysis(self, response: AnalysisResponse):
        """Save analysis to database"""
        try:
            # Convert to dict for JSON storage
            analysis_data = {
                'id': response.analysis_id,
                'document_id': response.document_id,
                'components': [c.model_dump() for c in response.components],
                'threats': [t.model_dump() for t in response.threats],
                'findings': [f.model_dump() for f in response.findings],
                'detailed_risks': [r.model_dump() for r in response.detailed_risks],
                'gap_analysis': response.gap_analysis.model_dump(),
                'summary': response.summary,
                'confidence_score': response.confidence_score,
                'analysis_metadata': response.analysis_metadata,
                'raw_llm_output': response.raw_llm_output
            }
            
            # Update database record
            analysis_record = self.db.query(AnalysisTable).filter(AnalysisTable.id == response.analysis_id).first()
            if analysis_record:
                analysis_record.results = analysis_data
                analysis_record.confidence_score = response.confidence_score
                analysis_record.status = response.status
                analysis_record.components = [c.model_dump() for c in response.components]
                analysis_record.threats = [t.model_dump() for t in response.threats]
                analysis_record.findings = [f.model_dump() for f in response.findings]
                analysis_record.detailed_risks = [r.model_dump() for r in response.detailed_risks]
                analysis_record.gap_analysis = response.gap_analysis.model_dump()
                analysis_record.summary = response.summary
                analysis_record.analysis_metadata = response.analysis_metadata
                analysis_record.raw_llm_output = response.raw_llm_output
                self.db.commit()
                
                logger.debug(f"Analysis saved to database", {
                    'analysis_id': response.analysis_id,
                    'status': response.status,
                    'findings_count': len(response.findings)
                })
            
        except Exception as e:
            logger.error(f"Failed to save analysis: {e}")
            raise
    
    async def get_analysis(self, analysis_id: str) -> Optional[AnalysisResponse]:
        """Get analysis by ID"""
        # Get analysis from SQL (AnalysisTable is still the primary store for analyses)
        db_analysis = self.db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
        
        if not db_analysis:
            return None
        
        # Convert database record to AnalysisResponse
        return AnalysisResponse(
            analysis_id=db_analysis.id,
            document_id=db_analysis.document_id,
            document_title=getattr(db_analysis, 'document_title', f"Document {db_analysis.document_id}"),
            timestamp=db_analysis.timestamp,
            status=db_analysis.status or "unknown",
            components=[Component(**comp) for comp in (db_analysis.components or [])],
            threats=[Threat(**threat) for threat in (db_analysis.threats or [])],
            findings=[Finding(**finding) for finding in (db_analysis.findings or [])],
            detailed_risks=[DetailedRisk(**risk) for risk in (db_analysis.detailed_risks or [])],
            gap_analysis=GapAnalysis(**(db_analysis.gap_analysis or {"missing_information": [], "unclear_requirements": [], "security_gaps": []})),
            summary=db_analysis.summary or {"executive_summary": "No summary available"},
            confidence_score=db_analysis.confidence_score or 0.0,
            analysis_metadata=db_analysis.analysis_metadata or {},
            raw_llm_output=db_analysis.raw_llm_output or ""
        )
    
    async def list_analyses(self, skip: int = 0, limit: int = 50) -> List[AnalysisResponse]:
        """List all analyses"""
        from app.database import DocumentTable
        
        # Use indexed query with proper ordering for fast pagination
        db_analyses = self.db.query(AnalysisTable).order_by(
            AnalysisTable.timestamp.desc()
        ).offset(skip).limit(limit).all()
        
        analyses = []
        for db_analysis in db_analyses:
            # Get document title from DocumentTable for better performance
            document_title = f"Document {db_analysis.document_id}"
            try:
                doc_record = self.db.query(DocumentTable).filter(DocumentTable.id == db_analysis.document_id).first()
                if doc_record and doc_record.filename:
                    document_title = doc_record.filename
            except Exception:
                pass  # Use default if document lookup fails
            
            # Convert to AnalysisResponse
            analysis_response = AnalysisResponse(
                analysis_id=db_analysis.id,
                document_id=db_analysis.document_id,
                document_title=document_title,
                timestamp=db_analysis.timestamp,
                status=db_analysis.status or "unknown",
                components=[Component(**comp) for comp in (db_analysis.components or [])],
                threats=[Threat(**threat) for threat in (db_analysis.threats or [])],
                findings=[Finding(**finding) for finding in (db_analysis.findings or [])],
                detailed_risks=[DetailedRisk(**risk) for risk in (db_analysis.detailed_risks or [])],
                gap_analysis=GapAnalysis(**(db_analysis.gap_analysis or {"missing_information": [], "unclear_requirements": [], "security_gaps": []})),
                summary=db_analysis.summary or {"executive_summary": "No summary available"},
                confidence_score=db_analysis.confidence_score or 0.0,
                analysis_metadata=db_analysis.analysis_metadata or {},
                raw_llm_output=db_analysis.raw_llm_output or ""
            )
            analyses.append(analysis_response)
        
        return analyses
    
    async def delete_analysis(self, analysis_id: str) -> bool:
        """Delete an analysis"""
        db_analysis = self.db.query(AnalysisTable).filter(
            AnalysisTable.id == analysis_id
        ).first()
        
        if not db_analysis:
            return False
        
        self.db.delete(db_analysis)
        self.db.commit()
        return True
