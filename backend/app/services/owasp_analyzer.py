"""
OWASP Top 10 Security Analysis Module

Implements comprehensive OWASP Top 10 vulnerability analysis
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.logging_config import get_logger
from app.models import Finding, Priority, SourceType
from app.services.llm_service import LLMService

logger = get_logger(__name__)

class OWASPAnalyzer:
    """Analyzes security issues against OWASP Top 10 framework"""
    
    OWASP_CATEGORIES = {
        "A01": {
            "title": "Broken Access Control",
            "description": "Enforcement of user, role, and permission restrictions",
            "key_areas": [
                "Authentication bypass",
                "Privilege escalation",
                "Insecure direct object references (IDOR)",
                "Missing access controls",
                "Horizontal/vertical privilege escalation"
            ]
        },
        "A02": {
            "title": "Cryptographic Failures",
            "description": "Protection of data in transit and at rest",
            "key_areas": [
                "Weak encryption algorithms",
                "Missing encryption",
                "Hardcoded credentials",
                "Insecure key management",
                "Unencrypted sensitive data"
            ]
        },
        "A03": {
            "title": "Injection",
            "description": "Untrusted data interpretation as executable code",
            "key_areas": [
                "SQL injection",
                "NoSQL injection",
                "OS command injection",
                "LDAP injection",
                "Template injection"
            ]
        },
        "A04": {
            "title": "Insecure Design",
            "description": "Missing or ineffective control design",
            "key_areas": [
                "Missing security requirements",
                "Inadequate threat modeling",
                "Missing security controls",
                "Weak authentication design",
                "Insufficient input validation design"
            ]
        },
        "A05": {
            "title": "Security Misconfiguration",
            "description": "Insecure default configurations and incomplete setups",
            "key_areas": [
                "Default credentials",
                "Unnecessary services enabled",
                "Outdated dependencies",
                "Missing security headers",
                "Verbose error messages"
            ]
        },
        "A06": {
            "title": "Vulnerable and Outdated Components",
            "description": "Use of components with known vulnerabilities",
            "key_areas": [
                "Outdated libraries",
                "Known CVEs",
                "Unsupported versions",
                "Unpatched dependencies",
                "Missing security updates"
            ]
        },
        "A07": {
            "title": "Authentication and Session Management Failures",
            "description": "Compromised user authentication and session handling",
            "key_areas": [
                "Weak password policies",
                "Session fixation",
                "Credential exposure",
                "Missing MFA",
                "Insecure session management"
            ]
        },
        "A08": {
            "title": "Software and Data Integrity Failures",
            "description": "Assumptions about software updates and CI/CD pipeline integrity",
            "key_areas": [
                "Insecure CI/CD",
                "Unsigned updates",
                "Insecure deserialization",
                "Missing integrity checks",
                "Unsafe dependencies"
            ]
        },
        "A09": {
            "title": "Logging and Monitoring Failures",
            "description": "Insufficient logging, detection, monitoring, and alerting",
            "key_areas": [
                "Missing audit logs",
                "Insufficient logging",
                "No security monitoring",
                "Missing alerts",
                "Inadequate incident response"
            ]
        },
        "A10": {
            "title": "Server-Side Request Forgery (SSRF)",
            "description": "Web application fetches remote resources without validating user input",
            "key_areas": [
                "Unvalidated URLs",
                "Missing URL validation",
                "Internal network access",
                "Cloud metadata exposure",
                "File access via SSRF"
            ]
        }
    }
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
    
    async def analyze_owasp_risks(
        self,
        components: List[Any],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive OWASP Top 10 analysis
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing OWASP findings and risk assessment
        """
        logger.info("Starting OWASP Top 10 analysis", {
            'component_count': len(components),
            'content_length': len(content)
        })
        
        findings = []
        risk_summary = {}
        
        # Analyze each OWASP category
        for category_code, category_info in self.OWASP_CATEGORIES.items():
            try:
                category_findings = await self._analyze_category(
                    category_code,
                    category_info,
                    components,
                    content
                )
                findings.extend(category_findings)
                risk_summary[category_code] = {
                    "title": category_info["title"],
                    "findings_count": len(category_findings),
                    "risk_level": self._calculate_risk_level(category_findings)
                }
            except Exception as e:
                logger.error(f"Error analyzing OWASP category {category_code}: {e}")
        
        logger.info("OWASP Top 10 analysis completed", {
            'total_findings': len(findings),
            'categories_analyzed': len(self.OWASP_CATEGORIES)
        })
        
        return {
            "findings": findings,
            "risk_summary": risk_summary,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "total_findings": len(findings),
            "critical_findings": len([f for f in findings if f.get('severity') == 'critical']),
            "high_findings": len([f for f in findings if f.get('severity') == 'high'])
        }
    
    async def _analyze_category(
        self,
        category_code: str,
        category_info: Dict[str, Any],
        components: List[Any],
        content: str
    ) -> List[Dict[str, Any]]:
        """Analyze a specific OWASP category"""
        
        prompt = f"""
        Perform a detailed security analysis for OWASP Top 10 category: {category_code} - {category_info['title']}
        
        Category Description: {category_info['description']}
        
        Key Areas to Check:
        {chr(10).join([f"- {area}" for area in category_info['key_areas']])}
        
        System Components:
        {chr(10).join([f"- {c.name if hasattr(c, 'name') else str(c)} ({c.type if hasattr(c, 'type') else 'unknown'})" for c in components])}
        
        Document Context:
        {content[:4000]}
        
        Analyze the system for vulnerabilities in this OWASP category. Consider:
        1. Explicit mentions of security controls (or lack thereof)
        2. Architecture patterns that may introduce this vulnerability
        3. Technology choices that affect this risk
        4. Compliance and regulatory implications
        
        Return a JSON object with this structure:
        {{
            "category_code": "{category_code}",
            "category_title": "{category_info['title']}",
            "findings": [
                {{
                    "id": "unique_finding_id",
                    "title": "Finding title",
                    "description": "Detailed description of the vulnerability",
                    "severity": "critical|high|medium|low",
                    "affected_components": ["component1", "component2"],
                    "evidence": "What in the document indicates this issue",
                    "recommendation": "Specific remediation steps",
                    "owasp_category": "{category_code}",
                    "risk_score": 1-10
                }}
            ],
            "risk_level": "critical|high|medium|low",
            "summary": "Overall assessment of this category's risk"
        }}
        """
        
        try:
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-5.1",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a cybersecurity expert specializing in OWASP Top 10 vulnerabilities. Provide detailed, actionable security analysis. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
            )
            
            result = json.loads(response.choices[0].message.content)
            findings = []
            
            for finding_data in result.get("findings", []):
                finding = {
                    "id": finding_data.get("id", f"owasp-{category_code}-{len(findings)}"),
                    "title": finding_data.get("title", ""),
                    "description": finding_data.get("description", ""),
                    "severity": finding_data.get("severity", "medium"),
                    "priority": self._severity_to_priority(finding_data.get("severity", "medium")),
                    "affected_components": finding_data.get("affected_components", []),
                    "evidence": finding_data.get("evidence", ""),
                    "recommendation": finding_data.get("recommendation", ""),
                    "owasp_category": category_code,
                    "risk_score": finding_data.get("risk_score", 5)
                }
                findings.append(finding)
            
            logger.info(f"OWASP {category_code} analysis found {len(findings)} findings")
            return findings
            
        except Exception as e:
            logger.error(f"Error analyzing OWASP category {category_code}: {e}")
            return []
    
    def _calculate_risk_level(self, findings: List[Dict[str, Any]]) -> str:
        """Calculate overall risk level for a category"""
        if not findings:
            return "low"
        
        critical_count = len([f for f in findings if f.get('severity') == 'critical'])
        high_count = len([f for f in findings if f.get('severity') == 'high'])
        
        if critical_count > 0:
            return "critical"
        elif high_count > 0:
            return "high"
        else:
            return "medium"
    
    def _severity_to_priority(self, severity: str) -> str:
        """Convert severity to priority level"""
        mapping = {
            "critical": "P0",
            "high": "P1",
            "medium": "P2",
            "low": "P3"
        }
        return mapping.get(severity, "P2")
