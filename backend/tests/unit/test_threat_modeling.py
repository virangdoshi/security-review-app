"""
Comprehensive test suite for threat modeling and security analysis.

This module tests threat modeling capabilities, vulnerability assessment,
security risk analysis, and defensive measures across the application.
"""

import asyncio
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple, Any
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from pydantic import BaseModel

# Mock application imports
from app.models.document import Document
from app.models.user import User
from app.models.security import SecurityAnalysis, Threat, Vulnerability, RiskAssessment
from app.services.security_service import SecurityService
from app.services.threat_modeling_service import ThreatModelingService
from app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MockThreat:
    """Mock threat model for testing"""
    
    def __init__(self, id: str, name: str, description: str, severity: str, 
                 category: str, likelihood: str, impact: str):
        self.id = id
        self.name = name
        self.description = description
        self.severity = severity
        self.category = category
        self.likelihood = likelihood
        self.impact = impact
        self.mitigations = []
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()


class MockVulnerability:
    """Mock vulnerability model for testing"""
    
    def __init__(self, id: str, title: str, description: str, severity: str,
                 cwe_id: str, cvss_score: float, affected_components: List[str]):
        self.id = id
        self.title = title
        self.description = description
        self.severity = severity
        self.cwe_id = cwe_id
        self.cvss_score = cvss_score
        self.affected_components = affected_components
        self.remediation = None
        self.discovered_at = datetime.utcnow()
        self.status = "open"


class MockRiskAssessment:
    """Mock risk assessment model for testing"""
    
    def __init__(self, id: str, threat_id: str, vulnerability_id: str, 
                 risk_score: float, risk_level: str, likelihood: str, impact: str):
        self.id = id
        self.threat_id = threat_id
        self.vulnerability_id = vulnerability_id
        self.risk_score = risk_score
        self.risk_level = risk_level
        self.likelihood = likelihood
        self.impact = impact
        self.mitigation_plan = None
        self.assessed_at = datetime.utcnow()


class MockSecurityService:
    """Mock security service for testing"""
    
    def __init__(self):
        self.threats = {}
        self.vulnerabilities = {}
        self.risk_assessments = {}
        self.security_analyses = {}
        self.scan_results = {}
        self.mitigation_strategies = {}
        
    async def identify_threats(self, system_components: List[str]) -> List[MockThreat]:
        """Identify potential threats for system components"""
        threats = []
        threat_types = [
            ("SQL_INJECTION", "SQL Injection Attack", "Injection of malicious SQL code", "HIGH", "Injection"),
            ("XSS", "Cross-Site Scripting", "Client-side script injection", "MEDIUM", "Injection"),
            ("CSRF", "Cross-Site Request Forgery", "Malicious request forgery", "MEDIUM", "Authentication"),
            ("AUTH_BYPASS", "Authentication Bypass", "Unauthorized access", "CRITICAL", "Authentication"),
            ("DATA_EXFILTRATION", "Data Exfiltration", "Unauthorized data extraction", "HIGH", "Data"),
            ("DOS_ATTACK", "Denial of Service", "Service availability disruption", "MEDIUM", "Availability"),
            ("PRIVILEGE_ESCALATION", "Privilege Escalation", "Elevated access rights", "HIGH", "Authorization"),
            ("INSECURE_CRYPTO", "Insecure Cryptography", "Weak encryption implementation", "MEDIUM", "Cryptography")
        ]
        
        for i, (threat_id, name, desc, severity, category) in enumerate(threat_types[:len(system_components)]):
            threat = MockThreat(
                id=f"threat_{i+1}",
                name=name,
                description=desc,
                severity=severity,
                category=category,
                likelihood="MEDIUM",
                impact=severity
            )
            threats.append(threat)
            self.threats[threat.id] = threat
            
        return threats
    
    async def scan_vulnerabilities(self, component: str) -> List[MockVulnerability]:
        """Scan for vulnerabilities in a component"""
        vulnerabilities = []
        vuln_types = [
            ("CWE-89", "SQL Injection", 9.0, "HIGH"),
            ("CWE-79", "XSS", 6.1, "MEDIUM"),
            ("CWE-352", "CSRF", 6.0, "MEDIUM"),
            ("CWE-287", "Auth Issues", 8.5, "HIGH"),
            ("CWE-200", "Info Exposure", 5.5, "MEDIUM"),
            ("CWE-400", "Resource Exhaustion", 7.5, "HIGH"),
            ("CWE-269", "Privilege Management", 7.0, "HIGH"),
            ("CWE-327", "Weak Crypto", 5.0, "MEDIUM")
        ]
        
        for i, (cwe_id, title, cvss, severity) in enumerate(vuln_types[:3]):
            vuln = MockVulnerability(
                id=f"vuln_{component}_{i+1}",
                title=title,
                description=f"{title} vulnerability in {component}",
                severity=severity,
                cwe_id=cwe_id,
                cvss_score=cvss,
                affected_components=[component]
            )
            vulnerabilities.append(vuln)
            self.vulnerabilities[vuln.id] = vuln
            
        return vulnerabilities
    
    async def assess_risk(self, threat: MockThreat, vulnerability: MockVulnerability) -> MockRiskAssessment:
        """Assess risk for threat-vulnerability combination"""
        # Calculate risk score based on CVSS and threat factors
        base_score = vulnerability.cvss_score
        likelihood_multiplier = {"LOW": 0.5, "MEDIUM": 1.0, "HIGH": 1.5}[threat.likelihood]
        impact_multiplier = {"LOW": 0.5, "MEDIUM": 1.0, "HIGH": 1.5, "CRITICAL": 2.0}[threat.impact]
        
        risk_score = base_score * likelihood_multiplier * impact_multiplier
        risk_score = min(10.0, risk_score)  # Cap at 10
        
        if risk_score >= 8.0:
            risk_level = "CRITICAL"
        elif risk_score >= 6.0:
            risk_level = "HIGH"
        elif risk_score >= 4.0:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"
        
        assessment = MockRiskAssessment(
            id=f"risk_{threat.id}_{vulnerability.id}",
            threat_id=threat.id,
            vulnerability_id=vulnerability.id,
            risk_score=risk_score,
            risk_level=risk_level,
            likelihood=threat.likelihood,
            impact=threat.impact
        )
        
        self.risk_assessments[assessment.id] = assessment
        return assessment
    
    async def generate_mitigation_plan(self, risk_assessment: MockRiskAssessment) -> Dict[str, Any]:
        """Generate mitigation plan for risk assessment"""
        threat = self.threats.get(risk_assessment.threat_id)
        vulnerability = self.vulnerabilities.get(risk_assessment.vulnerability_id)
        
        if not threat or not vulnerability:
            return {}
        
        plan = {
            "risk_id": risk_assessment.id,
            "threat_name": threat.name,
            "vulnerability_title": vulnerability.title,
            "risk_level": risk_assessment.risk_level,
            "mitigations": [],
            "priority": "HIGH" if risk_assessment.risk_level in ["CRITICAL", "HIGH"] else "MEDIUM",
            "estimated_effort": "MEDIUM",
            "timeline": "2-4 weeks"
        }
        
        # Add specific mitigations based on vulnerability type
        if "SQL" in vulnerability.title:
            plan["mitigations"].extend([
                "Implement parameterized queries",
                "Add input validation and sanitization",
                "Use ORM with built-in SQL injection protection"
            ])
        elif "XSS" in vulnerability.title:
            plan["mitigations"].extend([
                "Implement output encoding",
                "Add Content Security Policy headers",
                "Sanitize user input on server side"
            ])
        elif "CSRF" in vulnerability.title:
            plan["mitigations"].extend([
                "Implement CSRF tokens",
                "Add SameSite cookie attributes",
                "Verify referrer headers"
            ])
        else:
            plan["mitigations"].extend([
                "Conduct security code review",
                "Implement security testing",
                "Add security monitoring"
            ])
        
        self.mitigation_strategies[risk_assessment.id] = plan
        return plan
    
    async def perform_security_analysis(self, scope: Dict[str, Any]) -> SecurityAnalysis:
        """Perform comprehensive security analysis"""
        analysis = SecurityAnalysis(
            id=f"analysis_{int(time.time())}",
            scope=scope,
            threats_identified=len(self.threats),
            vulnerabilities_found=len(self.vulnerabilities),
            risks_assessed=len(self.risk_assessments),
            critical_risks=len([r for r in self.risk_assessments.values() if r.risk_level == "CRITICAL"]),
            high_risks=len([r for r in self.risk_assessments.values() if r.risk_level == "HIGH"]),
            analysis_date=datetime.utcnow(),
            status="completed"
        )
        
        self.security_analyses[analysis.id] = analysis
        return analysis


class MockThreatModelingService:
    """Mock threat modeling service for testing"""
    
    def __init__(self, security_service: MockSecurityService):
        self.security_service = security_service
        self.threat_models = {}
        self.attack_trees = {}
        self.security_controls = {}
        
    async def create_threat_model(self, system_name: str, components: List[str], 
                                  data_flows: List[Dict]) -> Dict[str, Any]:
        """Create threat model for system"""
        model = {
            "id": f"model_{system_name}_{int(time.time())}",
            "system_name": system_name,
            "components": components,
            "data_flows": data_flows,
            "threats": [],
            "vulnerabilities": [],
            "risks": [],
            "security_controls": [],
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        # Identify threats for each component
        for component in components:
            threats = await self.security_service.identify_threats([component])
            model["threats"].extend([t.__dict__ for t in threats])
            
            # Scan for vulnerabilities
            vulnerabilities = await self.security_service.scan_vulnerabilities(component)
            model["vulnerabilities"].extend([v.__dict__ for v in vulnerabilities])
        
        # Assess risks for threat-vulnerability combinations
        for threat_dict in model["threats"]:
            threat = MockThreat(**threat_dict)
            for vuln_dict in model["vulnerabilities"]:
                vuln = MockVulnerability(**vuln_dict)
                risk = await self.security_service.assess_risk(threat, vuln)
                model["risks"].append(risk.__dict__)
        
        self.threat_models[model["id"]] = model
        return model
    
    async def generate_attack_tree(self, threat_id: str) -> Dict[str, Any]:
        """Generate attack tree for threat"""
        threat = self.security_service.threats.get(threat_id)
        if not threat:
            return {}
        
        attack_tree = {
            "id": f"attack_tree_{threat_id}",
            "threat_id": threat_id,
            "threat_name": threat.name,
            "root_goal": threat.description,
            "attack_paths": [],
            "likelihood": threat.likelihood,
            "impact": threat.impact,
            "created_at": datetime.utcnow()
        }
        
        # Generate attack paths based on threat category
        if threat.category == "Injection":
            attack_tree["attack_paths"] = [
                {
                    "path_id": "path_1",
                    "description": "Direct SQL injection via input field",
                    "steps": [
                        "Identify input field",
                        "Craft malicious SQL payload",
                        "Submit payload",
                        "Execute unauthorized database operations"
                    ],
                    "required_skills": "Medium",
                    "tools_needed": ["SQLMap", "Burp Suite"],
                    "likelihood": "HIGH"
                },
                {
                    "path_id": "path_2", 
                    "description": "Blind SQL injection via error messages",
                    "steps": [
                        "Identify error-prone inputs",
                        "Extract database structure",
                        "Exfiltrate data incrementally"
                    ],
                    "required_skills": "High",
                    "tools_needed": ["SQLMap", "Custom scripts"],
                    "likelihood": "MEDIUM"
                }
            ]
        elif threat.category == "Authentication":
            attack_tree["attack_paths"] = [
                {
                    "path_id": "path_1",
                    "description": "Credential stuffing attack",
                    "steps": [
                        "Obtain credential list",
                        "Automate login attempts",
                        "Exploit successful authentication"
                    ],
                    "required_skills": "Low",
                    "tools_needed": ["Credential stuffing tools", "Proxy lists"],
                    "likelihood": "HIGH"
                }
            ]
        
        self.attack_trees[attack_tree["id"]] = attack_tree
        return attack_tree
    
    async def recommend_security_controls(self, risk_assessments: List[MockRiskAssessment]) -> List[Dict[str, Any]]:
        """Recommend security controls based on risk assessments"""
        controls = []
        control_categories = set()
        
        for risk in risk_assessments:
            threat = self.security_service.threats.get(risk.threat_id)
            if threat:
                control_categories.add(threat.category)
        
        # Generate controls based on categories
        if "Injection" in control_categories:
            controls.extend([
                {
                    "control_id": "ctrl_input_validation",
                    "name": "Input Validation and Sanitization",
                    "category": "Preventive",
                    "description": "Validate and sanitize all user inputs",
                    "implementation": "Server-side validation with allowlist approach",
                    "effectiveness": "HIGH",
                    "cost": "LOW"
                },
                {
                    "control_id": "ctrl_parameterized_queries",
                    "name": "Parameterized Database Queries",
                    "category": "Preventive", 
                    "description": "Use parameterized queries to prevent SQL injection",
                    "implementation": "Replace string concatenation with parameter binding",
                    "effectiveness": "HIGH",
                    "cost": "MEDIUM"
                }
            ])
        
        if "Authentication" in control_categories:
            controls.extend([
                {
                    "control_id": "ctrl_mfa",
                    "name": "Multi-Factor Authentication",
                    "category": "Preventive",
                    "description": "Require multiple factors for authentication",
                    "implementation": "Integrate TOTP/SMS-based 2FA",
                    "effectiveness": "HIGH",
                    "cost": "MEDIUM"
                },
                {
                    "control_id": "ctrl_rate_limiting",
                    "name": "Authentication Rate Limiting",
                    "category": "Detective",
                    "description": "Limit authentication attempts per time period",
                    "implementation": "Implement token bucket algorithm",
                    "effectiveness": "MEDIUM",
                    "cost": "LOW"
                }
            ])
        
        # Add general controls
        controls.extend([
            {
                "control_id": "ctrl_security_monitoring",
                "name": "Security Monitoring and Logging",
                "category": "Detective",
                "description": "Monitor security events and maintain audit logs",
                "implementation": "SIEM integration with real-time alerts",
                "effectiveness": "HIGH",
                "cost": "HIGH"
            },
            {
                "control_id": "ctrl_security_testing",
                "name": "Regular Security Testing",
                "category": "Detective",
                "description": "Conduct regular penetration testing and vulnerability scanning",
                "implementation": "Quarterly pentests and monthly scans",
                "effectiveness": "HIGH",
                "cost": "MEDIUM"
            }
        ])
        
        return controls


@pytest.fixture
def mock_security_service():
    """Create mock security service"""
    return MockSecurityService()


@pytest.fixture
def mock_threat_modeling_service(mock_security_service):
    """Create mock threat modeling service"""
    return MockThreatModelingService(mock_security_service)


@pytest.mark.asyncio
async def test_threat_identification(mock_security_service):
    """Test threat identification for system components"""
    components = ["web_server", "database", "authentication_service", "api_gateway"]
    
    threats = await mock_security_service.identify_threats(components)
    
    assert len(threats) == len(components)
    assert all(isinstance(threat, MockThreat) for threat in threats)
    assert all(threat.severity in ["LOW", "MEDIUM", "HIGH", "CRITICAL"] for threat in threats)
    assert all(threat.category in ["Injection", "Authentication", "Data", "Availability", "Authorization", "Cryptography"] for threat in threats)
    
    # Verify threat properties
    for threat in threats:
        assert threat.id
        assert threat.name
        assert threat.description
        assert threat.likelihood in ["LOW", "MEDIUM", "HIGH"]
        assert threat.impact in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
        assert threat.created_at
        assert threat.updated_at


@pytest.mark.asyncio
async def test_vulnerability_scanning(mock_security_service):
    """Test vulnerability scanning for components"""
    component = "web_application"
    
    vulnerabilities = await mock_security_service.scan_vulnerabilities(component)
    
    assert len(vulnerabilities) == 3  # Mock returns 3 vulnerabilities per component
    assert all(isinstance(vuln, MockVulnerability) for vuln in vulnerabilities)
    assert all(vuln.severity in ["LOW", "MEDIUM", "HIGH", "CRITICAL"] for vuln in vulnerabilities)
    assert all(vuln.cwe_id.startswith("CWE-") for vuln in vulnerabilities)
    assert all(0.0 <= vuln.cvss_score <= 10.0 for vuln in vulnerabilities)
    assert all(component in vuln.affected_components for vuln in vulnerabilities)
    
    # Verify vulnerability properties
    for vuln in vulnerabilities:
        assert vuln.id
        assert vuln.title
        assert vuln.description
        assert vuln.discovered_at
        assert vuln.status == "open"


@pytest.mark.asyncio
async def test_risk_assessment(mock_security_service):
    """Test risk assessment for threat-vulnerability combinations"""
    # Create threat and vulnerability
    threat = MockThreat(
        id="threat_1",
        name="SQL Injection",
        description="SQL injection attack",
        severity="HIGH",
        category="Injection",
        likelihood="HIGH",
        impact="HIGH"
    )
    
    vulnerability = MockVulnerability(
        id="vuln_1",
        title="SQL Injection",
        description="SQL injection vulnerability",
        severity="HIGH",
        cwe_id="CWE-89",
        cvss_score=9.0,
        affected_components=["database"]
    )
    
    assessment = await mock_security_service.assess_risk(threat, vulnerability)
    
    assert isinstance(assessment, MockRiskAssessment)
    assert assessment.threat_id == threat.id
    assert assessment.vulnerability_id == vulnerability.id
    assert 0.0 <= assessment.risk_score <= 10.0
    assert assessment.risk_level in ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    assert assessment.likelihood == threat.likelihood
    assert assessment.impact == threat.impact
    assert assessment.assessed_at
    
    # Verify risk calculation
    expected_score = vulnerability.cvss_score * 1.5 * 1.5  # HIGH likelihood and impact
    expected_score = min(10.0, expected_score)
    assert abs(assessment.risk_score - expected_score) < 0.1


@pytest.mark.asyncio
async def test_mitigation_planning(mock_security_service):
    """Test mitigation plan generation"""
    # Create risk assessment
    threat = MockThreat(
        id="threat_1",
        name="SQL Injection",
        description="SQL injection attack",
        severity="HIGH",
        category="Injection",
        likelihood="HIGH",
        impact="HIGH"
    )
    
    vulnerability = MockVulnerability(
        id="vuln_1",
        title="SQL Injection",
        description="SQL injection vulnerability",
        severity="HIGH",
        cwe_id="CWE-89",
        cvss_score=9.0,
        affected_components=["database"]
    )
    
    mock_security_service.threats[threat.id] = threat
    mock_security_service.vulnerabilities[vulnerability.id] = vulnerability
    
    risk_assessment = await mock_security_service.assess_risk(threat, vulnerability)
    mitigation_plan = await mock_security_service.generate_mitigation_plan(risk_assessment)
    
    assert mitigation_plan
    assert "risk_id" in mitigation_plan
    assert "threat_name" in mitigation_plan
    assert "vulnerability_title" in mitigation_plan
    assert "risk_level" in mitigation_plan
    assert "mitigations" in mitigation_plan
    assert "priority" in mitigation_plan
    assert "estimated_effort" in mitigation_plan
    assert "timeline" in mitigation_plan
    
    # Verify mitigations for SQL injection
    assert len(mitigation_plan["mitigations"]) > 0
    assert any("parameterized" in mitigation.lower() for mitigation in mitigation_plan["mitigations"])
    assert any("input validation" in mitigation.lower() for mitigation in mitigation_plan["mitigations"])


@pytest.mark.asyncio
async def test_comprehensive_security_analysis(mock_security_service):
    """Test comprehensive security analysis"""
    scope = {
        "system_name": "web_application",
        "components": ["web_server", "database", "auth_service"],
        "data_classifications": ["PII", "Financial", "Public"],
        "compliance_requirements": ["GDPR", "PCI-DSS"]
    }
    
    # Perform threat identification and vulnerability scanning
    for component in scope["components"]:
        await mock_security_service.identify_threats([component])
        await mock_security_service.scan_vulnerabilities(component)
    
    # Perform risk assessments
    for threat in mock_security_service.threats.values():
        for vulnerability in mock_security_service.vulnerabilities.values():
            await mock_security_service.assess_risk(threat, vulnerability)
    
    # Generate security analysis
    analysis = await mock_security_service.perform_security_analysis(scope)
    
    assert isinstance(analysis, SecurityAnalysis)
    assert analysis.scope == scope
    assert analysis.threats_identified == len(mock_security_service.threats)
    assert analysis.vulnerabilities_found == len(mock_security_service.vulnerabilities)
    assert analysis.risks_assessed == len(mock_security_service.risk_assessments)
    assert analysis.critical_risks >= 0
    assert analysis.high_risks >= 0
    assert analysis.analysis_date
    assert analysis.status == "completed"


@pytest.mark.asyncio
async def test_threat_model_creation(mock_threat_modeling_service):
    """Test threat model creation"""
    system_name = "ecommerce_platform"
    components = ["web_frontend", "api_gateway", "order_service", "payment_service", "user_service"]
    data_flows = [
        {"from": "web_frontend", "to": "api_gateway", "data_type": "user_requests"},
        {"from": "api_gateway", "to": "order_service", "data_type": "order_data"},
        {"from": "api_gateway", "to": "payment_service", "data_type": "payment_info"}
    ]
    
    threat_model = await mock_threat_modeling_service.create_threat_model(
        system_name, components, data_flows
    )
    
    assert threat_model
    assert "id" in threat_model
    assert threat_model["system_name"] == system_name
    assert threat_model["components"] == components
    assert threat_model["data_flows"] == data_flows
    assert len(threat_model["threats"]) > 0
    assert len(threat_model["vulnerabilities"]) > 0
    assert len(threat_model["risks"]) > 0
    assert threat_model["created_at"]
    assert threat_model["updated_at"]
    
    # Verify threats are identified for each component
    assert len(threat_model["threats"]) >= len(components)
    
    # Verify vulnerabilities are found for each component
    assert len(threat_model["vulnerabilities"]) >= len(components) * 3  # 3 vulns per component


@pytest.mark.asyncio
async def test_attack_tree_generation(mock_threat_modeling_service):
    """Test attack tree generation for threats"""
    # Create a threat first
    threat = MockThreat(
        id="threat_sql_injection",
        name="SQL Injection",
        description="SQL injection attack vector",
        severity="HIGH",
        category="Injection",
        likelihood="HIGH",
        impact="HIGH"
    )
    
    mock_threat_modeling_service.security_service.threats[threat.id] = threat
    
    attack_tree = await mock_threat_modeling_service.generate_attack_tree(threat.id)
    
    assert attack_tree
    assert attack_tree["threat_id"] == threat.id
    assert attack_tree["threat_name"] == threat.name
    assert attack_tree["root_goal"] == threat.description
    assert attack_tree["likelihood"] == threat.likelihood
    assert attack_tree["impact"] == threat.impact
    assert attack_tree["created_at"]
    
    # Verify attack paths
    assert len(attack_tree["attack_paths"]) > 0
    for path in attack_tree["attack_paths"]:
        assert "path_id" in path
        assert "description" in path
        assert "steps" in path
        assert "required_skills" in path
        assert "tools_needed" in path
        assert "likelihood" in path
        assert len(path["steps"]) > 0


@pytest.mark.asyncio
async def test_security_control_recommendations(mock_threat_modeling_service):
    """Test security control recommendations"""
    # Create risk assessments
    risk_assessments = []
    
    # Create injection-related risk
    threat_injection = MockThreat(
        id="threat_injection",
        name="SQL Injection",
        description="SQL injection attack",
        severity="HIGH",
        category="Injection",
        likelihood="HIGH",
        impact="HIGH"
    )
    
    vuln_injection = MockVulnerability(
        id="vuln_injection",
        title="SQL Injection",
        description="SQL injection vulnerability",
        severity="HIGH",
        cwe_id="CWE-89",
        cvss_score=9.0,
        affected_components=["database"]
    )
    
    mock_threat_modeling_service.security_service.threats[threat_injection.id] = threat_injection
    mock_threat_modeling_service.security_service.vulnerabilities[vuln_injection.id] = vuln_injection
    
    risk_injection = await mock_threat_modeling_service.security_service.assess_risk(
        threat_injection, vuln_injection
    )
    risk_assessments.append(risk_injection)
    
    # Create authentication-related risk
    threat_auth = MockThreat(
        id="threat_auth",
        name="Authentication Bypass",
        description="Authentication bypass attack",
        severity="CRITICAL",
        category="Authentication",
        likelihood="MEDIUM",
        impact="CRITICAL"
    )
    
    vuln_auth = MockVulnerability(
        id="vuln_auth",
        title="Weak Authentication",
        description="Weak authentication mechanism",
        severity="HIGH",
        cwe_id="CWE-287",
        cvss_score=8.5,
        affected_components=["auth_service"]
    )
    
    mock_threat_modeling_service.security_service.threats[threat_auth.id] = threat_auth
    mock_threat_modeling_service.security_service.vulnerabilities[vuln_auth.id] = vuln_auth
    
    risk_auth = await mock_threat_modeling_service.security_service.assess_risk(
        threat_auth, vuln_auth
    )
    risk_assessments.append(risk_auth)
    
    # Get security control recommendations
    controls = await mock_threat_modeling_service.recommend_security_controls(risk_assessments)
    
    assert len(controls) > 0
    
    # Verify injection-related controls
    injection_controls = [c for c in controls if "input" in c["name"].lower() or "parameterized" in c["name"].lower()]
    assert len(injection_controls) > 0
    
    # Verify authentication-related controls
    auth_controls = [c for c in controls if "authentication" in c["name"].lower() or "mfa" in c["name"].lower()]
    assert len(auth_controls) > 0
    
    # Verify control properties
    for control in controls:
        assert "control_id" in control
        assert "name" in control
        assert "category" in control
        assert "description" in control
        assert "implementation" in control
        assert "effectiveness" in control
        assert "cost" in control
        assert control["category"] in ["Preventive", "Detective", "Corrective"]
        assert control["effectiveness"] in ["LOW", "MEDIUM", "HIGH"]
        assert control["cost"] in ["LOW", "MEDIUM", "HIGH"]


@pytest.mark.asyncio
async def test_threat_modeling_performance(mock_threat_modeling_service):
    """Test threat modeling performance with large systems"""
    import time
    
    # Create a large system
    components = [f"service_{i}" for i in range(50)]
    data_flows = [
        {"from": f"service_{i}", "to": f"service_{i+1}", "data_type": "api_calls"}
        for i in range(49)
    ]
    
    start_time = time.time()
    
    threat_model = await mock_threat_modeling_service.create_threat_model(
        "large_system", components, data_flows
    )
    
    end_time = time.time()
    duration = end_time - start_time
    
    # Should complete within reasonable time (adjust threshold as needed)
    assert duration < 10.0  # 10 seconds max
    
    # Verify comprehensive analysis
    assert len(threat_model["threats"]) >= len(components)
    assert len(threat_model["vulnerabilities"]) >= len(components) * 3
    assert len(threat_model["risks"]) > 0


@pytest.mark.asyncio
async def test_concurrent_threat_analysis(mock_threat_modeling_service):
    """Test concurrent threat analysis operations"""
    components = ["web_server", "database", "cache", "message_queue"]
    
    async def analyze_component(component):
        threats = await mock_threat_modeling_service.security_service.identify_threats([component])
        vulnerabilities = await mock_threat_modeling_service.security_service.scan_vulnerabilities(component)
        
        risk_assessments = []
        for threat in threats:
            for vulnerability in vulnerabilities:
                risk = await mock_threat_modeling_service.security_service.assess_risk(threat, vulnerability)
                risk_assessments.append(risk)
        
        return {
            "component": component,
            "threats": len(threats),
            "vulnerabilities": len(vulnerabilities),
            "risks": len(risk_assessments)
        }
    
    # Run analyses concurrently
    tasks = [analyze_component(component) for component in components]
    results = await asyncio.gather(*tasks)
    
    assert len(results) == len(components)
    
    for result in results:
        assert result["threats"] > 0
        assert result["vulnerabilities"] > 0
        assert result["risks"] > 0


@pytest.mark.asyncio
async def test_threat_modeling_error_handling(mock_threat_modeling_service):
    """Test threat modeling error handling"""
    # Test with invalid threat ID
    invalid_attack_tree = await mock_threat_modeling_service.generate_attack_tree("invalid_threat_id")
    assert invalid_attack_tree == {}
    
    # Test with empty components list
    empty_model = await mock_threat_modeling_service.create_threat_model(
        "empty_system", [], []
    )
    assert empty_model["components"] == []
    assert empty_model["data_flows"] == []
    assert len(empty_model["threats"]) == 0
    assert len(empty_model["vulnerabilities"]) == 0
    assert len(empty_model["risks"]) == 0
    
    # Test with empty risk assessments
    empty_controls = await mock_threat_modeling_service.recommend_security_controls([])
    assert len(empty_controls) > 0  # Should still return general controls


@pytest.mark.asyncio
async def test_threat_modeling_integration(mock_threat_modeling_service):
    """Test complete threat modeling workflow integration"""
    # 1. Create threat model
    system_name = "financial_platform"
    components = ["web_app", "api_gateway", "transaction_service", "user_service", "reporting_service"]
    data_flows = [
        {"from": "web_app", "to": "api_gateway", "data_type": "user_requests"},
        {"from": "api_gateway", "to": "transaction_service", "data_type": "transaction_data"},
        {"from": "api_gateway", "to": "user_service", "data_type": "user_data"},
        {"from": "transaction_service", "to": "reporting_service", "data_type": "transaction_records"}
    ]
    
    threat_model = await mock_threat_modeling_service.create_threat_model(
        system_name, components, data_flows
    )
    
    # 2. Generate attack trees for high-risk threats
    high_risk_threats = [
        threat["id"] for threat in threat_model["threats"]
        if threat["severity"] in ["HIGH", "CRITICAL"]
    ]
    
    attack_trees = []
    for threat_id in high_risk_threats[:3]:  # Limit to 3 for test performance
        attack_tree = await mock_threat_modeling_service.generate_attack_tree(threat_id)
        if attack_tree:
            attack_trees.append(attack_tree)
    
    # 3. Create risk assessments from model data
    risk_assessments = []
    for risk_data in threat_model["risks"][:10]:  # Limit for test performance
        # Convert dict back to MockRiskAssessment
        risk = MockRiskAssessment(
            id=risk_data["id"],
            threat_id=risk_data["threat_id"],
            vulnerability_id=risk_data["vulnerability_id"],
            risk_score=risk_data["risk_score"],
            risk_level=risk_data["risk_level"],
            likelihood=risk_data["likelihood"],
            impact=risk_data["impact"]
        )
        risk_assessments.append(risk)
    
    # 4. Get security control recommendations
    controls = await mock_threat_modeling_service.recommend_security_controls(risk_assessments)
    
    # 5. Verify integration results
    assert threat_model["system_name"] == system_name
    assert len(threat_model["components"]) == len(components)
    assert len(threat_model["threats"]) > 0
    assert len(threat_model["vulnerabilities"]) > 0
    assert len(threat_model["risks"]) > 0
    
    assert len(attack_trees) > 0
    for attack_tree in attack_trees:
        assert "attack_paths" in attack_tree
        assert len(attack_tree["attack_paths"]) > 0
    
    assert len(controls) > 0
    assert any(control["category"] == "Preventive" for control in controls)
    assert any(control["category"] == "Detective" for control in controls)


if __name__ == "__main__":
    pytest.main([__file__])
