"""
Comprehensive Security Analysis Service

Orchestrates multi-stage security analysis using OWASP, MITRE ATT&CK, NIST, and CIS frameworks
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.logging_config import get_logger
from app.models import Component, Finding, Priority, SourceType, Threat
from app.services.llm_service import LLMService
from app.services.owasp_analyzer import OWASPAnalyzer
from app.services.mitre_analyzer import MitreAnalyzer
from app.services.compliance_analyzer import ComplianceAnalyzer

logger = get_logger(__name__)

class ComprehensiveSecurityAnalyzer:
    """
    Multi-stage security analysis combining multiple frameworks:
    - OWASP Top 10
    - MITRE ATT&CK
    - NIST Cybersecurity Framework
    - CIS Controls
    """
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
        self.owasp_analyzer = OWASPAnalyzer(llm_service)
        self.mitre_analyzer = MitreAnalyzer(llm_service)
        self.compliance_analyzer = ComplianceAnalyzer(llm_service)
    
    async def perform_comprehensive_analysis(
        self,
        components: List[Component],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive multi-stage security analysis
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing complete security analysis
        """
        logger.info("=== STARTING COMPREHENSIVE SECURITY ANALYSIS ===", {
            'component_count': len(components),
            'content_length': len(content),
            'user_id': user_id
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
        
        # Stage 1: Deep Architecture Understanding
        try:
            logger.info("Stage 1: Analyzing system architecture and data flows")
            architecture_analysis = await self._analyze_architecture(components, content)
            analysis_results["architecture_analysis"] = architecture_analysis
            analysis_results["stages_completed"].append("architecture_analysis")
            logger.info("Stage 1 completed: Architecture analysis")
        except Exception as e:
            logger.error(f"Stage 1 failed: {e}")
        
        # Stage 2: OWASP Top 10 Analysis
        try:
            logger.info("Stage 2: Performing OWASP Top 10 analysis")
            owasp_results = await self.owasp_analyzer.analyze_owasp_risks(
                components, content, user_id
            )
            analysis_results["owasp_analysis"] = owasp_results
            analysis_results["all_findings"].extend(owasp_results.get("findings", []))
            analysis_results["stages_completed"].append("owasp_analysis")
            logger.info(f"Stage 2 completed: Found {len(owasp_results.get('findings', []))} OWASP findings")
        except Exception as e:
            logger.error(f"Stage 2 failed: {e}")
        
        # Stage 3: MITRE ATT&CK Analysis
        try:
            logger.info("Stage 3: Performing MITRE ATT&CK threat analysis")
            mitre_results = await self.mitre_analyzer.analyze_attack_vectors(
                components, content, user_id
            )
            analysis_results["mitre_analysis"] = mitre_results
            analysis_results["all_threats"].extend(mitre_results.get("threats", []))
            analysis_results["stages_completed"].append("mitre_analysis")
            logger.info(f"Stage 3 completed: Found {len(mitre_results.get('threats', []))} MITRE threats")
        except Exception as e:
            logger.error(f"Stage 3 failed: {e}")
        
        # Stage 4: NIST Compliance Analysis
        try:
            logger.info("Stage 4: Performing NIST CSF compliance analysis")
            nist_results = await self.compliance_analyzer.analyze_nist_compliance(
                components, content, user_id
            )
            analysis_results["nist_analysis"] = nist_results
            analysis_results["compliance_gaps"].extend(nist_results.get("findings", []))
            analysis_results["stages_completed"].append("nist_analysis")
            logger.info(f"Stage 4 completed: Found {len(nist_results.get('findings', []))} NIST gaps")
        except Exception as e:
            logger.error(f"Stage 4 failed: {e}")
        
        # Stage 5: CIS Controls Analysis
        try:
            logger.info("Stage 5: Performing CIS Controls compliance analysis")
            cis_results = await self.compliance_analyzer.analyze_cis_compliance(
                components, content, user_id
            )
            analysis_results["cis_analysis"] = cis_results
            analysis_results["compliance_gaps"].extend(cis_results.get("findings", []))
            analysis_results["stages_completed"].append("cis_analysis")
            logger.info(f"Stage 5 completed: Found {len(cis_results.get('findings', []))} CIS gaps")
        except Exception as e:
            logger.error(f"Stage 5 failed: {e}")
        
        # Stage 6: Vulnerability Assessment
        try:
            logger.info("Stage 6: Performing vulnerability assessment")
            vuln_assessment = await self._perform_vulnerability_assessment(
                components, content, analysis_results.get("all_findings", [])
            )
            analysis_results["vulnerability_assessment"] = vuln_assessment
            analysis_results["all_findings"].extend(vuln_assessment.get("findings", []))
            analysis_results["stages_completed"].append("vulnerability_assessment")
            logger.info(f"Stage 6 completed: Found {len(vuln_assessment.get('findings', []))} vulnerabilities")
        except Exception as e:
            logger.error(f"Stage 6 failed: {e}")
        
        # Stage 7: Risk Prioritization and Synthesis
        try:
            logger.info("Stage 7: Synthesizing findings and prioritizing risks")
            risk_summary = await self._synthesize_findings(
                analysis_results.get("all_findings", []),
                analysis_results.get("all_threats", []),
                components
            )
            analysis_results["risk_summary"] = risk_summary
            analysis_results["stages_completed"].append("risk_synthesis")
            logger.info("Stage 7 completed: Risk synthesis and prioritization")
        except Exception as e:
            logger.error(f"Stage 7 failed: {e}")
        
        # Calculate overall metrics
        analysis_results["analysis_metrics"] = {
            "total_findings": len(analysis_results.get("all_findings", [])),
            "total_threats": len(analysis_results.get("all_threats", [])),
            "total_compliance_gaps": len(analysis_results.get("compliance_gaps", [])),
            "critical_findings": len([f for f in analysis_results.get("all_findings", []) if f.get("severity") == "critical"]),
            "high_findings": len([f for f in analysis_results.get("all_findings", []) if f.get("severity") == "high"]),
            "stages_completed": len(analysis_results.get("stages_completed", [])),
            "duration_seconds": (datetime.utcnow() - start_time).total_seconds()
        }
        
        logger.info("=== COMPREHENSIVE SECURITY ANALYSIS COMPLETED ===", {
            'total_findings': analysis_results["analysis_metrics"]["total_findings"],
            'total_threats': analysis_results["analysis_metrics"]["total_threats"],
            'critical_findings': analysis_results["analysis_metrics"]["critical_findings"],
            'duration_seconds': analysis_results["analysis_metrics"]["duration_seconds"],
            'stages_completed': len(analysis_results.get("stages_completed", []))
        })
        
        return analysis_results
    
    async def _analyze_architecture(
        self,
        components: List[Component],
        content: str
    ) -> Dict[str, Any]:
        """Analyze system architecture and data flows"""
        
        prompt = f"""
        Perform a detailed analysis of the system architecture described in the document.
        
        Components:
        {chr(10).join([f"- {c.name} ({c.type}): {c.description}" for c in components])}
        
        Document Context:
        {content[:5000]}
        
        Analyze:
        1. Data flows between components
        2. Trust boundaries and security zones
        3. External interfaces and attack surfaces
        4. Authentication and authorization mechanisms
        5. Data classification and sensitivity
        6. Deployment architecture
        7. Scalability and resilience considerations
        
        Return a JSON object with this structure:
        {{
            "data_flows": [
                {{
                    "from": "source_component",
                    "to": "destination_component",
                    "data_type": "type of data",
                    "security_level": "public|internal|confidential|restricted",
                    "encryption_required": true/false,
                    "authentication_required": true/false
                }}
            ],
            "trust_boundaries": [
                {{
                    "name": "boundary_name",
                    "components": ["comp1", "comp2"],
                    "security_controls": ["control1", "control2"],
                    "gaps": ["gap1", "gap2"]
                }}
            ],
            "attack_surfaces": [
                {{
                    "name": "surface_name",
                    "components": ["comp1"],
                    "exposure_level": "internal|external|hybrid",
                    "potential_threats": ["threat1", "threat2"]
                }}
            ],
            "architecture_assessment": {{
                "strengths": ["strength1", "strength2"],
                "weaknesses": ["weakness1", "weakness2"],
                "recommendations": ["rec1", "rec2"]
            }}
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a systems architect and security expert. Analyze system architecture for security implications. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.error(f"Architecture analysis failed: {e}")
            return {}
    
    async def _perform_vulnerability_assessment(
        self,
        components: List[Component],
        content: str,
        existing_findings: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Perform vulnerability assessment"""
        
        prompt = f"""
        Perform a comprehensive vulnerability assessment based on the system components and existing findings.
        
        Components:
        {chr(10).join([f"- {c.name} ({c.type})" for c in components])}
        
        Existing Findings (to avoid duplication):
        {json.dumps([f.get('title') for f in existing_findings[:10]], indent=2)}
        
        Document Context:
        {content[:4000]}
        
        Identify vulnerabilities that haven't been covered by OWASP or MITRE analysis:
        1. Configuration vulnerabilities
        2. Deployment vulnerabilities
        3. Operational vulnerabilities
        4. Supply chain vulnerabilities
        5. Third-party integration vulnerabilities
        
        Return a JSON object with this structure:
        {{
            "findings": [
                {{
                    "id": "vuln_id",
                    "title": "Vulnerability title",
                    "description": "Detailed description",
                    "severity": "critical|high|medium|low",
                    "affected_components": ["comp1"],
                    "evidence": "Evidence from document",
                    "recommendation": "How to fix",
                    "cvss_score": 7.5,
                    "category": "configuration|deployment|operational|supply_chain"
                }}
            ]
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a vulnerability assessment expert. Identify configuration, deployment, and operational vulnerabilities. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.error(f"Vulnerability assessment failed: {e}")
            return {"findings": []}
    
    async def _synthesize_findings(
        self,
        findings: List[Dict[str, Any]],
        threats: List[Dict[str, Any]],
        components: List[Component]
    ) -> Dict[str, Any]:
        """Synthesize all findings into prioritized risk summary"""
        
        prompt = f"""
        Synthesize the following security findings and threats into a comprehensive risk assessment.
        
        Total Findings: {len(findings)}
        Total Threats: {len(threats)}
        
        Sample Findings:
        {json.dumps(findings[:5], indent=2)}
        
        Sample Threats:
        {json.dumps(threats[:5], indent=2)}
        
        Components:
        {chr(10).join([f"- {c.name}" for c in components])}
        
        Provide:
        1. Risk prioritization (top 10 risks)
        2. Risk scoring and justification
        3. Business impact assessment
        4. Remediation roadmap
        5. Quick wins vs long-term improvements
        
        Return a JSON object with this structure:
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
                    "quick_wins": ["action1", "action2"]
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
                "low_count": 15
            }}
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a risk management expert. Synthesize security findings into actionable risk assessments. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            return result
            
        except Exception as e:
            logger.error(f"Risk synthesis failed: {e}")
            return {}
