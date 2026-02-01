"""
OWASP Top 10 2025 Security Analysis Module

Implements comprehensive OWASP Top 10 2025 vulnerability analysis
including LLM-specific risks when AI/ML components are detected.
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime

from app.logging_config import get_logger
from app.models import Finding, Priority, SourceType
from app.services.llm_service import LLMService

logger = get_logger(__name__)

class OWASP2025Analyzer:
    """Analyzes security issues against OWASP Top 10 2025 framework"""
    
    OWASP_2025_CATEGORIES = {
        "A01": {
            "title": "Broken Access Control",
            "description": "Enforcement of user, role, and permission restrictions",
            "key_areas": [
                "Authentication bypass",
                "Privilege escalation",
                "Insecure direct object references (IDOR)",
                "Missing access controls",
                "Horizontal/vertical privilege escalation",
                "API access control failures"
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
                "Unencrypted sensitive data",
                "Quantum-resistant cryptography gaps"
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
                "Template injection",
                "GraphQL injection",
                "LLM prompt injection"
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
                "Insufficient input validation design",
                "AI/ML security design gaps"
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
                "Verbose error messages",
                "Cloud security misconfigurations",
                "AI model configuration issues"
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
                "Missing security updates",
                "Vulnerable ML models and datasets"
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
                "Insecure session management",
                "AI model authentication bypasses"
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
                "Unsafe dependencies",
                "AI model integrity and provenance issues",
                "Training data poisoning"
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
                "Inadequate incident response",
                "AI model behavior monitoring gaps"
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
                "File access via SSRF",
                "AI model SSRF vulnerabilities"
            ]
        }
    }
    
    # LLM-specific security risks
    LLM_SECURITY_RISKS = {
        "LLM01": {
            "title": "Prompt Injection",
            "description": "Malicious prompts that manipulate AI behavior",
            "category": "A03",
            "severity": "critical"
        },
        "LLM02": {
            "title": "Insecure Output Handling",
            "description": "AI outputs containing sensitive data or malicious content",
            "category": "A02",
            "severity": "high"
        },
        "LLM03": {
            "title": "Training Data Poisoning",
            "description": "Compromised training data affecting model behavior",
            "category": "A08",
            "severity": "critical"
        },
        "LLM04": {
            "title": "Model Inversion",
            "description": "Extracting training data through model queries",
            "category": "A02",
            "severity": "high"
        },
        "LLM05": {
            "title": "Model Theft",
            "description": "Unauthorized extraction of AI model weights",
            "category": "A06",
            "severity": "high"
        },
        "LLM06": {
            "title": "Adversarial Attacks",
            "description": "Input perturbations causing model misclassification",
            "category": "A05",
            "severity": "medium"
        },
        "LLM07": {
            "title": "Supply Chain Attacks",
            "description": "Compromised pre-trained models or datasets",
            "category": "A06",
            "severity": "critical"
        },
        "LLM08": {
            "title": "Excessive Agency",
            "description": "AI systems with unauthorized autonomous actions",
            "category": "A01",
            "severity": "high"
        },
        "LLM09": {
            "title": "Data Privacy Violations",
            "description": "AI systems processing personal data without consent",
            "category": "A02",
            "severity": "high"
        },
        "LLM10": {
            "title": "Unbounded Resource Consumption",
            "description": "AI systems causing resource exhaustion",
            "category": "A05",
            "severity": "medium"
        }
    }
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
    
    async def analyze_owasp_2025_risks(
        self,
        components: List[Any],
        content: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Perform comprehensive OWASP Top 10 2025 analysis
        
        Args:
            components: System components to analyze
            content: Document content
            user_id: User ID for context
            
        Returns:
            Dictionary containing OWASP 2025 findings and risk assessment
        """
        logger.info("Starting OWASP Top 10 2025 analysis", {
            'component_count': len(components),
            'content_length': len(content)
        })
        
        # Check for AI/LLM components
        ai_components = self._detect_ai_components(components, content)
        has_ai_components = len(ai_components) > 0
        
        findings = []
        risk_summary = {}
        
        # Analyze each OWASP 2025 category
        for category_code, category_info in self.OWASP_2025_CATEGORIES.items():
            try:
                category_findings = await self._analyze_category_2025(
                    category_code,
                    category_info,
                    components,
                    content,
                    ai_components
                )
                findings.extend(category_findings)
                risk_summary[category_code] = {
                    "title": category_info["title"],
                    "findings_count": len(category_findings),
                    "risk_level": self._calculate_risk_level(category_findings)
                }
            except Exception as e:
                logger.error(f"Error analyzing OWASP 2025 category {category_code}: {e}")
        
        # Add LLM-specific findings if AI components detected
        if has_ai_components:
            try:
                logger.info("AI/LLM components detected, adding LLM security analysis")
                llm_findings = await self._analyze_llm_security_risks(
                    ai_components,
                    content
                )
                findings.extend(llm_findings)
                risk_summary["LLM_SECURITY"] = {
                    "title": "LLM Security Risks",
                    "findings_count": len(llm_findings),
                    "risk_level": self._calculate_risk_level(llm_findings)
                }
            except Exception as e:
                logger.error(f"Error analyzing LLM security risks: {e}")
        
        logger.info("OWASP Top 10 2025 analysis completed", {
            'total_findings': len(findings),
            'categories_analyzed': len(self.OWASP_2025_CATEGORIES),
            'ai_components_detected': has_ai_components,
            'llm_findings': len([f for f in findings if f.get('id', '').startswith('llm-')])
        })
        
        return {
            "findings": findings,
            "risk_summary": risk_summary,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "total_findings": len(findings),
            "critical_findings": len([f for f in findings if f.get('severity') == 'critical']),
            "high_findings": len([f for f in findings if f.get('severity') == 'high']),
            "owasp_version": "2025",
            "ai_components": ai_components,
            "llm_security_enabled": has_ai_components
        }
    
    def _detect_ai_components(self, components: List[Any], content: str) -> List[Dict[str, Any]]:
        """Detect AI/LLM components in the system"""
        ai_components = []
        content_lower = content.lower()
        
        # Check components for AI/LLM indicators
        for component in components:
            comp_name = getattr(component, 'name', '').lower()
            comp_type = getattr(component, 'type', '').lower()
            comp_desc = getattr(component, 'description', '').lower()
            
            ai_indicators = [
                'ai', 'llm', 'machine learning', 'ml', 'neural', 'transformer',
                'gpt', 'bert', 'openai', 'anthropic', 'huggingface', 'tensorflow',
                'pytorch', 'scikit-learn', 'nlp', 'natural language', 'chatbot',
                'recommendation', 'prediction', 'classification', 'regression',
                'model', 'training', 'inference', 'embedding', 'vector database'
            ]
            
            # Check if component is AI-related
            if any(indicator in comp_name or indicator in comp_type or indicator in comp_desc for indicator in ai_indicators):
                ai_components.append({
                    "name": getattr(component, 'name', 'Unknown AI Component'),
                    "type": getattr(component, 'type', 'ai'),
                    "description": getattr(component, 'description', 'AI/ML component'),
                    "technologies": getattr(component, 'technologies', []),
                    "id": getattr(component, 'id', f"ai-{len(ai_components)}")
                })
        
        # Also check content for AI mentions
        ai_content_indicators = [
            'artificial intelligence', 'machine learning model', 'neural network',
            'deep learning', 'large language model', 'llm', 'transformer model',
            'ai model', 'ml model', 'training data', 'inference pipeline'
        ]
        
        content_has_ai = any(indicator in content_lower for indicator in ai_content_indicators)
        
        if content_has_ai and not ai_components:
            # Add generic AI component if content mentions AI but no components detected
            ai_components.append({
                "name": "AI/ML System",
                "type": "ai",
                "description": "Artificial Intelligence or Machine Learning system mentioned in document",
                "technologies": [],
                "id": "ai-generic"
            })
        
        return ai_components
    
    async def _analyze_category_2025(
        self,
        category_code: str,
        category_info: Dict[str, Any],
        components: List[Any],
        content: str,
        ai_components: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Analyze a specific OWASP 2025 category"""
        
        prompt = f"""
        Perform detailed security analysis for OWASP Top 10 2025 category: {category_code} - {category_info['title']}
        
        Category Description: {category_info['description']}
        
        Key Areas to Check:
        {chr(10).join([f"- {area}" for area in category_info['key_areas']])}
        
        System Components:
        {chr(10).join([f"- {c.name if hasattr(c, 'name') else str(c)} ({c.type if hasattr(c, 'type') else 'unknown'})" for c in components])}
        
        AI/ML Components Detected:
        {chr(10).join([f"- {comp['name']} ({comp['type']})" for comp in ai_components]) if ai_components else "None detected"}
        
        Document Context:
        {content[:4000]}
        
        Analyze the system for vulnerabilities in this OWASP 2025 category. Consider:
        1. Explicit mentions of security controls (or lack thereof)
        2. Architecture patterns that may introduce this vulnerability
        3. Technology choices that affect this risk
        4. Compliance and regulatory implications
        5. AI/ML specific risks if applicable
        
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
                    "priority": "P0|P1|P2|P3",
                    "affected_components": ["component1", "component2"],
                    "evidence": "What in the document indicates this issue",
                    "recommendation": "Specific remediation steps",
                    "owasp_category": "{category_code}",
                    "risk_score": 1-10,
                    "ai_related": true/false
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
                        "content": "You are a cybersecurity expert specializing in OWASP Top 10 2025 vulnerabilities. Provide detailed, actionable security analysis with AI/ML awareness. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            findings = []
            
            for finding_data in result.get("findings", []):
                finding = {
                    "id": finding_data.get("id", f"owasp-2025-{category_code}-{len(findings)}"),
                    "title": finding_data.get("title", ""),
                    "description": finding_data.get("description", ""),
                    "severity": finding_data.get("severity", "medium"),
                    "priority": finding_data.get("priority", "P2"),
                    "affected_components": finding_data.get("affected_components", []),
                    "evidence": finding_data.get("evidence", ""),
                    "recommendation": finding_data.get("recommendation", ""),
                    "owasp_category": category_code,
                    "risk_score": finding_data.get("risk_score", 5),
                    "ai_related": finding_data.get("ai_related", False)
                }
                findings.append(finding)
            
            logger.info(f"OWASP 2025 {category_code} analysis found {len(findings)} findings")
            return findings
            
        except Exception as e:
            logger.error(f"Error analyzing OWASP 2025 category {category_code}: {e}")
            return []
    
    async def _analyze_llm_security_risks(
        self,
        ai_components: List[Dict[str, Any]],
        content: str
    ) -> List[Dict[str, Any]]:
        """Analyze LLM-specific security risks"""
        
        prompt = f"""
        Perform comprehensive LLM security risk analysis for the following AI/ML components:
        
        AI/ML Components:
        {chr(10).join([f"- {comp['name']} ({comp['type']}): {comp['description']}" for comp in ai_components])}
        
        Document Context:
        {content[:4000]}
        
        Analyze for LLM-specific security risks:
        
        1. Prompt Injection (LLM01): Malicious prompts manipulating AI behavior
        2. Insecure Output Handling (LLM02): AI outputs with sensitive/malicious content
        3. Training Data Poisoning (LLM03): Compromised training data affecting behavior
        4. Model Inversion (LLM04): Training data extraction through queries
        5. Model Theft (LLM05): Unauthorized model weight extraction
        6. Adversarial Attacks (LLM06): Input perturbations causing misclassification
        7. Supply Chain Attacks (LLM07): Compromised pre-trained models/datasets
        8. Excessive Agency (LLM08): Unauthorized autonomous actions
        9. Data Privacy Violations (LLM09): Personal data processing without consent
        10. Unbounded Resource Consumption (LLM10): Resource exhaustion
        
        Return JSON:
        {{
            "llm_findings": [
                {{
                    "id": "llm-risk-1",
                    "llm_category": "LLM01",
                    "title": "Risk title",
                    "description": "Detailed description",
                    "severity": "critical|high|medium|low",
                    "affected_components": ["comp1"],
                    "evidence": "Evidence from document",
                    "recommendation": "How to mitigate",
                    "risk_score": 8.5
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
                        "content": "You are an AI security expert specializing in LLM/ML security risks. Provide detailed analysis of AI-specific vulnerabilities. Always respond with valid JSON."
                    },
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            findings = []
            
            for finding_data in result.get("llm_findings", []):
                finding = {
                    "id": finding_data.get("id", f"llm-{len(findings)}"),
                    "title": finding_data.get("title", ""),
                    "description": finding_data.get("description", ""),
                    "severity": finding_data.get("severity", "medium"),
                    "priority": self._severity_to_priority(finding_data.get("severity", "medium")),
                    "affected_components": finding_data.get("affected_components", []),
                    "evidence": finding_data.get("evidence", ""),
                    "recommendation": finding_data.get("recommendation", ""),
                    "llm_category": finding_data.get("llm_category", ""),
                    "risk_score": finding_data.get("risk_score", 5),
                    "ai_related": True,
                    "owasp_category": "LLM_SECURITY"
                }
                findings.append(finding)
            
            logger.info(f"LLM security analysis found {len(findings)} LLM-specific risks")
            return findings
            
        except Exception as e:
            logger.error(f"Error analyzing LLM security risks: {e}")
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
