"""
NIST and CIS Controls Compliance Analysis Module

Implements compliance mapping against NIST CSF and CIS Controls
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.logging_config import get_logger
from app.services.llm_service import LLMService

logger = get_logger(__name__)

class ComplianceAnalyzer:
    """Analyzes compliance against NIST and CIS frameworks"""
    
    NIST_FUNCTIONS = {
        "identify": {
            "title": "Identify",
            "description": "Develop organizational understanding to manage cybersecurity risk",
            "categories": [
                "Asset Management",
                "Business Environment",
                "Governance",
                "Risk Assessment",
                "Risk Management Strategy"
            ]
        },
        "protect": {
            "title": "Protect",
            "description": "Implement safeguards to ensure delivery of critical services",
            "categories": [
                "Access Control",
                "Awareness and Training",
                "Data Security",
                "Information Protection Processes and Procedures",
                "Protective Technology"
            ]
        },
        "detect": {
            "title": "Detect",
            "description": "Implement monitoring to identify cybersecurity events",
            "categories": [
                "Anomalies and Events",
                "Security Continuous Monitoring",
                "Detection Processes"
            ]
        },
        "respond": {
            "title": "Respond",
            "description": "Take action regarding detected cybersecurity incidents",
            "categories": [
                "Response Planning",
                "Communications",
                "Analysis",
                "Mitigation",
                "Improvements"
            ]
        },
        "recover": {
            "title": "Recover",
            "description": "Restore capabilities or services after cybersecurity incidents",
            "categories": [
                "Recovery Planning",
                "Improvements",
                "Communications"
            ]
        }
    }
    
    CIS_CONTROLS = [
        {
            "id": "1",
            "title": "Inventory and Control of Enterprise Assets",
            "description": "Actively manage all hardware devices and software assets"
        },
        {
            "id": "2",
            "title": "Inventory and Control of Software Assets",
            "description": "Actively manage all software to enable organizational objectives"
        },
        {
            "id": "3",
            "title": "Data Protection",
            "description": "Protect data in transit and at rest"
        },
        {
            "id": "4",
            "title": "Secure Configuration Management",
            "description": "Establish and implement secure configuration standards"
        },
        {
            "id": "5",
            "title": "Access Control Management",
            "description": "Use processes and technology to manage user access"
        },
        {
            "id": "6",
            "title": "Secure Access to Assets",
            "description": "Manage authentication and authorization to assets"
        },
        {
            "id": "7",
            "title": "Continuous Vulnerability Management",
            "description": "Continuously acquire, assess, and take action on new information"
        },
        {
            "id": "8",
            "title": "Audit Log Management",
            "description": "Collect, alert, review, and retain system audit logs"
        },
        {
            "id": "9",
            "title": "Email and Web Browser Protections",
            "description": "Protect email and web browsers from malware and attacks"
        },
        {
            "id": "10",
            "title": "Malware Defenses",
            "description": "Prevent and detect malware on systems"
        },
        {
            "id": "11",
            "title": "Data Recovery Capabilities",
            "description": "Establish and maintain data recovery capabilities"
        },
        {
            "id": "12",
            "title": "Security Awareness Program",
            "description": "Establish a security awareness program"
        },
        {
            "id": "13",
            "title": "Security Skills Assessment and Training",
            "description": "Establish and maintain a security training program"
        },
        {
            "id": "14",
            "title": "Security Incident Response",
            "description": "Establish and maintain incident response capabilities"
        },
        {
            "id": "15",
            "title": "Service Provider Management",
            "description": "Manage security of service providers"
        },
        {
            "id": "16",
            "title": "Application Software Security",
            "description": "Manage the security of applications"
        },
        {
            "id": "17",
            "title": "Secure System Architecture and Engineering",
            "description": "Design systems with security in mind"
        },
        {
            "id": "18",
            "title": "Authorize, Manage and Audit Network Access",
            "description": "Manage network access and segmentation"
        },
        {
            "id": "19",
            "title": "Secure Network Engineering",
            "description": "Design and implement secure network architecture"
        },
        {
            "id": "20",
            "title": "Penetration Testing",
            "description": "Conduct regular penetration testing"
        }
    ]
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
    
    async def analyze_nist_compliance(
        self,
        components: List[Any],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive NIST CSF compliance analysis
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing NIST compliance assessment
        """
        logger.info("Starting NIST CSF compliance analysis", {
            'component_count': len(components),
            'content_length': len(content)
        })
        
        compliance_findings = []
        function_assessments = {}
        
        # Analyze each NIST function
        for function_key, function_info in self.NIST_FUNCTIONS.items():
            try:
                findings = await self._analyze_nist_function(
                    function_key,
                    function_info,
                    components,
                    content
                )
                compliance_findings.extend(findings)
                function_assessments[function_key] = {
                    "title": function_info["title"],
                    "findings_count": len(findings),
                    "compliance_level": self._calculate_compliance_level(findings)
                }
            except Exception as e:
                logger.error(f"Error analyzing NIST function {function_key}: {e}")
        
        logger.info("NIST CSF analysis completed", {
            'total_findings': len(compliance_findings),
            'functions_analyzed': len(self.NIST_FUNCTIONS)
        })
        
        return {
            "findings": compliance_findings,
            "function_assessments": function_assessments,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "overall_compliance": self._calculate_overall_compliance(function_assessments),
            "total_gaps": len(compliance_findings)
        }
    
    async def analyze_cis_compliance(
        self,
        components: List[Any],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive CIS Controls compliance analysis
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing CIS compliance assessment
        """
        logger.info("Starting CIS Controls compliance analysis", {
            'component_count': len(components),
            'content_length': len(content)
        })
        
        compliance_findings = []
        control_assessments = {}
        
        # Analyze each CIS control
        for control in self.CIS_CONTROLS:
            try:
                findings = await self._analyze_cis_control(
                    control,
                    components,
                    content
                )
                compliance_findings.extend(findings)
                control_assessments[control["id"]] = {
                    "title": control["title"],
                    "findings_count": len(findings),
                    "compliance_level": self._calculate_compliance_level(findings)
                }
            except Exception as e:
                logger.error(f"Error analyzing CIS control {control['id']}: {e}")
        
        logger.info("CIS Controls analysis completed", {
            'total_findings': len(compliance_findings),
            'controls_analyzed': len(self.CIS_CONTROLS)
        })
        
        return {
            "findings": compliance_findings,
            "control_assessments": control_assessments,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "overall_compliance": self._calculate_overall_compliance(control_assessments),
            "total_gaps": len(compliance_findings)
        }
    
    async def _analyze_nist_function(
        self,
        function_key: str,
        function_info: Dict[str, Any],
        components: List[Any],
        content: str
    ) -> List[Dict[str, Any]]:
        """Analyze a specific NIST function"""
        
        prompt = f"""
        Perform compliance assessment for NIST CSF function: {function_info['title']}
        
        Function Description: {function_info['description']}
        
        Categories:
        {chr(10).join([f"- {cat}" for cat in function_info['categories']])}
        
        System Components:
        {chr(10).join([f"- {c.name if hasattr(c, 'name') else str(c)} ({c.type if hasattr(c, 'type') else 'unknown'})" for c in components])}
        
        Document Context:
        {content[:4000]}
        
        Assess compliance with this NIST function. Identify:
        1. What controls are implemented
        2. What controls are missing
        3. Gaps in current implementation
        4. Recommendations for improvement
        
        Return a JSON object with this structure:
        {{
            "function": "{function_key}",
            "function_title": "{function_info['title']}",
            "findings": [
                {{
                    "id": "unique_finding_id",
                    "category": "NIST category",
                    "title": "Finding title",
                    "description": "Description of gap or issue",
                    "compliance_status": "compliant|partial|non-compliant",
                    "affected_components": ["component1"],
                    "recommendation": "How to achieve compliance",
                    "priority": "critical|high|medium|low"
                }}
            ],
            "compliance_level": "compliant|partial|non-compliant"
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a compliance expert specializing in NIST Cybersecurity Framework. Provide detailed compliance assessments. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            findings = []
            
            for finding_data in result.get("findings", []):
                finding = {
                    "id": finding_data.get("id", f"nist-{function_key}-{len(findings)}"),
                    "framework": "nist_csf",
                    "function": function_key,
                    "category": finding_data.get("category", ""),
                    "title": finding_data.get("title", ""),
                    "description": finding_data.get("description", ""),
                    "compliance_status": finding_data.get("compliance_status", "partial"),
                    "affected_components": finding_data.get("affected_components", []),
                    "recommendation": finding_data.get("recommendation", ""),
                    "priority": finding_data.get("priority", "medium")
                }
                findings.append(finding)
            
            logger.info(f"NIST {function_key} analysis found {len(findings)} gaps")
            return findings
            
        except Exception as e:
            logger.error(f"Error analyzing NIST function {function_key}: {e}")
            return []
    
    async def _analyze_cis_control(
        self,
        control: Dict[str, str],
        components: List[Any],
        content: str
    ) -> List[Dict[str, Any]]:
        """Analyze a specific CIS control"""
        
        prompt = f"""
        Perform compliance assessment for CIS Control {control['id']}: {control['title']}
        
        Description: {control['description']}
        
        System Components:
        {chr(10).join([f"- {c.name if hasattr(c, 'name') else str(c)} ({c.type if hasattr(c, 'type') else 'unknown'})" for c in components])}
        
        Document Context:
        {content[:4000]}
        
        Assess compliance with this CIS control. Identify:
        1. Current implementation status
        2. Gaps in implementation
        3. Specific recommendations
        4. Implementation priority
        
        Return a JSON object with this structure:
        {{
            "control_id": "{control['id']}",
            "control_title": "{control['title']}",
            "findings": [
                {{
                    "id": "unique_finding_id",
                    "title": "Finding title",
                    "description": "Description of gap",
                    "compliance_status": "compliant|partial|non-compliant",
                    "affected_components": ["component1"],
                    "recommendation": "How to achieve compliance",
                    "implementation_effort": "low|medium|high",
                    "priority": "critical|high|medium|low"
                }}
            ],
            "compliance_level": "compliant|partial|non-compliant"
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a compliance expert specializing in CIS Controls. Provide detailed compliance assessments and implementation guidance. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            findings = []
            
            for finding_data in result.get("findings", []):
                finding = {
                    "id": finding_data.get("id", f"cis-{control['id']}-{len(findings)}"),
                    "framework": "cis_controls",
                    "control_id": control["id"],
                    "title": finding_data.get("title", ""),
                    "description": finding_data.get("description", ""),
                    "compliance_status": finding_data.get("compliance_status", "partial"),
                    "affected_components": finding_data.get("affected_components", []),
                    "recommendation": finding_data.get("recommendation", ""),
                    "implementation_effort": finding_data.get("implementation_effort", "medium"),
                    "priority": finding_data.get("priority", "medium")
                }
                findings.append(finding)
            
            logger.info(f"CIS Control {control['id']} analysis found {len(findings)} gaps")
            return findings
            
        except Exception as e:
            logger.error(f"Error analyzing CIS control {control['id']}: {e}")
            return []
    
    def _calculate_compliance_level(self, findings: List[Dict[str, Any]]) -> str:
        """Calculate compliance level based on findings"""
        if not findings:
            return "compliant"
        
        non_compliant = len([f for f in findings if f.get('compliance_status') == 'non-compliant'])
        partial = len([f for f in findings if f.get('compliance_status') == 'partial'])
        
        if non_compliant > 0:
            return "non-compliant"
        elif partial > 0:
            return "partial"
        else:
            return "compliant"
    
    def _calculate_overall_compliance(self, assessments: Dict[str, Any]) -> str:
        """Calculate overall compliance across all functions/controls"""
        if not assessments:
            return "unknown"
        
        levels = [a.get('compliance_level', 'unknown') for a in assessments.values()]
        
        if 'non-compliant' in levels:
            return "non-compliant"
        elif 'partial' in levels:
            return "partial"
        else:
            return "compliant"
