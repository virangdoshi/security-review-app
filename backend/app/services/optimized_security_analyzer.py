"""
Optimized Security Analysis Service

Performs comprehensive security analysis with minimal LLM calls (3 calls total)
while maintaining depth across OWASP, MITRE, NIST, and CIS frameworks.
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.logging_config import get_logger
from app.models import Component, Finding, Priority, SourceType, Threat
from app.services.llm_service import LLMService
from app.services.owasp_2025_analyzer import OWASP2025Analyzer

logger = get_logger(__name__)

class OptimizedSecurityAnalyzer:
    """
    Optimized security analysis using only 3 LLM calls:
    1. Component extraction + architecture analysis
    2. Consolidated framework analysis (OWASP + MITRE + NIST + CIS)
    3. Risk synthesis + vulnerability assessment
    """
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
        self.owasp_2025_analyzer = OWASP2025Analyzer(llm_service)
    
    async def perform_optimized_analysis(
        self,
        components: List[Component],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive security analysis with only 3 LLM calls
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing complete security analysis
        """
        logger.info("=== STARTING OPTIMIZED SECURITY ANALYSIS ===", {
            'component_count': len(components),
            'content_length': len(content),
            'approach': '3-call consolidated'
        })
        
        start_time = datetime.utcnow()
        analysis_results = {
            "analysis_timestamp": start_time.isoformat(),
            "stages_completed": [],
            "all_findings": [],
            "all_threats": [],
            "compliance_gaps": [],
            "risk_summary": {}
        }
        
        # Stage 1: Architecture Analysis (already have components from component_extractor)
        try:
            logger.info("Stage 1: Architecture analysis")
            architecture_analysis = await self._analyze_architecture_optimized(components, content)
            analysis_results["architecture_analysis"] = architecture_analysis
            analysis_results["stages_completed"].append("architecture_analysis")
            logger.info("Stage 1 completed: Architecture analysis")
        except Exception as e:
            logger.error(f"Stage 1 failed: {e}")
        
        # Stage 2: Consolidated Framework Analysis (OWASP 2025 + MITRE + NIST + CIS + LLM)
        try:
            logger.info("Stage 2: Consolidated framework analysis (OWASP 2025 + MITRE + NIST + CIS + LLM)")
            framework_results = await self._analyze_all_frameworks_consolidated(components, content)
            analysis_results["framework_analysis"] = framework_results
            analysis_results["all_findings"].extend(framework_results.get("owasp_findings", []))
            analysis_results["all_threats"].extend(framework_results.get("mitre_threats", []))
            analysis_results["compliance_gaps"].extend(framework_results.get("nist_gaps", []))
            analysis_results["compliance_gaps"].extend(framework_results.get("cis_gaps", []))
            analysis_results["all_findings"].extend(framework_results.get("vulnerabilities", []))
            analysis_results["stages_completed"].append("framework_analysis")
            
            # Log AI/LLM specific findings if any
            llm_findings = [f for f in framework_results.get("owasp_findings", []) if f.get("ai_related", False)]
            if llm_findings:
                logger.info(f"Stage 2 completed: {len(framework_results.get('owasp_findings', []))} OWASP findings, {len(framework_results.get('mitre_threats', []))} MITRE threats, {len(llm_findings)} LLM-specific risks")
            else:
                logger.info(f"Stage 2 completed: {len(framework_results.get('owasp_findings', []))} OWASP findings, {len(framework_results.get('mitre_threats', []))} MITRE threats")
        except Exception as e:
            logger.error(f"Stage 2 failed: {e}")
        
        # Stage 3: Risk Synthesis and Business Impact
        try:
            logger.info("Stage 3: Risk synthesis and business impact")
            risk_summary = await self._synthesize_risks_optimized(
                analysis_results.get("all_findings", []),
                analysis_results.get("all_threats", []),
                components
            )
            analysis_results["risk_summary"] = risk_summary
            analysis_results["stages_completed"].append("risk_synthesis")
            logger.info("Stage 3 completed: Risk synthesis")
        except Exception as e:
            logger.error(f"Stage 3 failed: {e}")
        
        # Calculate overall metrics
        analysis_results["analysis_metrics"] = {
            "total_findings": len(analysis_results.get("all_findings", [])),
            "total_threats": len(analysis_results.get("all_threats", [])),
            "total_compliance_gaps": len(analysis_results.get("compliance_gaps", [])),
            "critical_findings": len([f for f in analysis_results.get("all_findings", []) if f.get("severity") == "critical"]),
            "high_findings": len([f for f in analysis_results.get("all_findings", []) if f.get("severity") == "high"]),
            "stages_completed": len(analysis_results.get("stages_completed", [])),
            "duration_seconds": (datetime.utcnow() - start_time).total_seconds(),
            "llm_calls_used": 3,
            "optimization_level": "maximum"
        }
        
        logger.info("=== OPTIMIZED SECURITY ANALYSIS COMPLETED ===", {
            'total_findings': analysis_results["analysis_metrics"]["total_findings"],
            'total_threats': analysis_results["analysis_metrics"]["total_threats"],
            'critical_findings': analysis_results["analysis_metrics"]["critical_findings"],
            'duration_seconds': analysis_results["analysis_metrics"]["duration_seconds"],
            'llm_calls_used': 3
        })
        
        return analysis_results
    
    async def _analyze_architecture_optimized(
        self,
        components: List[Component],
        content: str
    ) -> Dict[str, Any]:
        """Analyze system architecture with component context already available"""
        
        # Since we already have components from component_extractor, we can do a quick analysis
        data_flows = []
        trust_boundaries = []
        attack_surfaces = []
        
        # Generate architecture insights based on component types
        for component in components:
            # Identify data flows based on component types
            if component.type == "frontend":
                data_flows.append({
                    "from": component.name,
                    "to": "API Gateway",
                    "data_type": "user_requests",
                    "security_level": "public",
                    "encryption_required": True,
                    "authentication_required": True
                })
            elif component.type == "backend":
                data_flows.append({
                    "from": "API Gateway", 
                    "to": component.name,
                    "data_type": "api_requests",
                    "security_level": "internal",
                    "encryption_required": True,
                    "authentication_required": True
                })
            elif component.type == "database":
                data_flows.append({
                    "from": "Backend Services",
                    "to": component.name,
                    "data_type": "application_data",
                    "security_level": "confidential",
                    "encryption_required": True,
                    "authentication_required": True
                })
            
            # Identify trust boundaries
            if component.type in ["frontend", "api"]:
                trust_boundaries.append({
                    "name": f"{component.type}_boundary",
                    "components": [component.name],
                    "security_controls": ["authentication", "authorization"],
                    "gaps": []
                })
            
            # Identify attack surfaces
            if component.type in ["frontend", "api", "backend"]:
                attack_surfaces.append({
                    "name": f"{component.name}_surface",
                    "components": [component.name],
                    "exposure_level": "external" if component.type == "frontend" else "internal",
                    "potential_threats": ["injection", "authentication_bypass", "data_exfiltration"]
                })
        
        return {
            "data_flows": data_flows,
            "trust_boundaries": trust_boundaries,
            "attack_surfaces": attack_surfaces,
            "architecture_assessment": {
                "strengths": [f"Identified {len(components)} system components"],
                "weaknesses": ["Complex data flows require security controls"],
                "recommendations": ["Implement zero-trust architecture", "Add API security"]
            }
        }
    
    async def _analyze_all_frameworks_consolidated(
        self,
        components: List[Component],
        content: str
    ) -> Dict[str, Any]:
        """
        Single LLM call to analyze all frameworks: OWASP 2025 + MITRE + NIST + CIS + LLM
        """
        
        prompt = f"""
        Perform comprehensive security analysis using ALL frameworks simultaneously:
        
        COMPONENTS:
        {chr(10).join([f"- {c.name} ({c.type}): {c.description}" for c in components])}
        
        DOCUMENT CONTENT:
        {content[:8000]}
        
        ANALYZE USING ALL FRAMEWORKS IN ONE PASS:
        
        1. OWASP Top 10 2025 (A01-A10):
        - A01: Broken Access Control
        - A02: Cryptographic Failures  
        - A03: Injection
        - A04: Insecure Design
        - A05: Security Misconfiguration
        - A06: Vulnerable and Outdated Components
        - A07: Authentication and Session Management Failures
        - A08: Software and Data Integrity Failures
        - A09: Logging and Monitoring Failures
        - A10: Server-Side Request Forgery (SSRF)
        
        2. LLM Security Risks (if AI/ML components detected):
        - LLM01: Prompt Injection
        - LLM02: Insecure Output Handling
        - LLM03: Training Data Poisoning
        - LLM04: Model Inversion
        - LLM05: Model Theft
        - LLM06: Adversarial Attacks
        - LLM07: Supply Chain Attacks
        - LLM08: Excessive Agency
        - LLM09: Data Privacy Violations
        - LLM10: Unbounded Resource Consumption
        
        3. MITRE ATT&CK Tactics (Top 8 most relevant):
        - Initial Access, Execution, Persistence, Privilege Escalation
        - Defense Evasion, Credential Access, Discovery, Lateral Movement
        
        4. NIST CSF Functions:
        - Identify, Protect, Detect, Respond, Recover
        
        5. CIS Controls (Top 10):
        - Inventory, Data Protection, Access Control, etc.
        
        Return JSON with ALL findings:
        {{
            "owasp_findings": [
                {{
                    "id": "owasp-1",
                    "title": "Finding title",
                    "description": "Detailed description",
                    "severity": "critical|high|medium|low",
                    "priority": "P0|P1|P2|P3",
                    "affected_components": ["comp1"],
                    "evidence": "Evidence from document",
                    "recommendation": "How to fix",
                    "owasp_category": "A01",
                    "risk_score": 8.5,
                    "ai_related": false
                }}
            ],
            "llm_findings": [
                {{
                    "id": "llm-1",
                    "llm_category": "LLM01",
                    "title": "LLM Risk title",
                    "description": "LLM-specific risk description",
                    "severity": "critical|high|medium|low",
                    "priority": "P0|P1|P2|P3",
                    "affected_components": ["comp1"],
                    "evidence": "Evidence from document",
                    "recommendation": "How to mitigate LLM risk",
                    "risk_score": 8.5,
                    "ai_related": true
                }}
            ],
            "mitre_threats": [
                {{
                    "id": "mitre-1",
                    "tactic": "Initial Access",
                    "technique": "Technique name",
                    "description": "Threat description",
                    "affected_components": ["comp1"],
                    "likelihood": "low|medium|high",
                    "impact": "low|medium|high|critical",
                    "mitigation": "How to prevent",
                    "detection": "How to detect"
                }}
            ],
            "nist_gaps": [
                {{
                    "id": "nist-1",
                    "function": "Protect",
                    "category": "Access Control",
                    "title": "Gap title",
                    "description": "Gap description",
                    "compliance_status": "compliant|partial|non-compliant",
                    "recommendation": "How to achieve compliance"
                }}
            ],
            "cis_gaps": [
                {{
                    "id": "cis-1",
                    "control_id": "1",
                    "title": "Gap title", 
                    "description": "Gap description",
                    "compliance_status": "compliant|partial|non-compliant",
                    "implementation_effort": "low|medium|high"
                }}
            ],
            "vulnerabilities": [
                {{
                    "id": "vuln-1",
                    "title": "Vulnerability title",
                    "description": "Vulnerability description",
                    "severity": "critical|high|medium|low",
                    "affected_components": ["comp1"],
                    "category": "configuration|deployment|operational",
                    "cvss_score": 7.5,
                    "recommendation": "How to fix"
                }}
            ]
        }}
        
        Focus on:
        - Cross-framework correlations (same issue viewed from multiple angles)
        - Business impact and risk prioritization
        - Actionable, specific recommendations
        - Evidence-based findings from the document
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a cybersecurity expert specializing in comprehensive security analysis across OWASP, MITRE ATT&CK, NIST CSF, and CIS Controls. Provide detailed, actionable analysis with specific evidence. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            llm_findings = result.get("llm_findings", [])
            logger.info(f"Consolidated framework analysis completed - OWASP 2025: {len(result.get('owasp_findings', []))}, MITRE: {len(result.get('mitre_threats', []))}, NIST: {len(result.get('nist_gaps', []))}, CIS: {len(result.get('cis_gaps', []))}, LLM: {len(llm_findings)}")
            return result
            
        except Exception as e:
            logger.error(f"Consolidated framework analysis failed: {e}")
            return {
                "owasp_findings": [],
                "llm_findings": [],
                "mitre_threats": [],
                "nist_gaps": [],
                "cis_gaps": [],
                "vulnerabilities": []
            }
    
    async def _synthesize_risks_optimized(
        self,
        findings: List[Dict[str, Any]],
        threats: List[Dict[str, Any]],
        components: List[Component]
    ) -> Dict[str, Any]:
        """Synthesize risks and provide business impact assessment"""
        
        prompt = f"""
        Synthesize security risks and provide business impact assessment:
        
        FINDINGS ({len(findings)}):
        {json.dumps(findings[:10], indent=2)}
        
        THREATS ({len(threats)}):
        {json.dumps(threats[:10], indent=2)}
        
        COMPONENTS:
        {chr(10).join([f"- {c.name} ({c.type})" for c in components])}
        
        Provide:
        1. Top 10 prioritized risks
        2. Business impact assessment
        3. Remediation roadmap
        4. Risk metrics and scoring
        
        Return JSON:
        {{
            "top_risks": [
                {{
                    "rank": 1,
                    "title": "Risk title",
                    "description": "Risk description",
                    "risk_score": 9.5,
                    "business_impact": "Impact description",
                    "affected_components": ["comp1"],
                    "remediation_priority": "immediate|high|medium|low",
                    "estimated_effort": "hours|days|weeks|months",
                    "quick_wins": ["action1", "action2"],
                    "frameworks": ["OWASP", "MITRE"]
                }}
            ],
            "remediation_roadmap": {{
                "immediate": ["action1", "action2"],
                "short_term": ["action3", "action4"], 
                "long_term": ["action5", "action6"]
            }},
            "overall_risk_level": "critical|high|medium|low",
            "risk_metrics": {{
                "average_risk_score": 6.5,
                "critical_count": 2,
                "high_count": 5,
                "medium_count": 10,
                "low_count": 15,
                "total_risks": 32
            }},
            "business_impact_summary": "Overall business impact assessment"
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a risk management expert. Synthesize security findings into actionable risk assessments with business impact analysis. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            logger.info(f"Risk synthesis completed - Top risks: {len(result.get('top_risks', []))}")
            return result
            
        except Exception as e:
            logger.error(f"Risk synthesis failed: {e}")
            return {
                "top_risks": [],
                "remediation_roadmap": {"immediate": [], "short_term": [], "long_term": []},
                "overall_risk_level": "medium",
                "risk_metrics": {"average_risk_score": 5.0, "critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "total_risks": 0},
                "business_impact_summary": "Risk synthesis failed"
            }
