"""
Compliance assessment prompt templates.

Provides centralized prompts for NIST, CIS, OWASP, and other
compliance framework assessments.
"""

from typing import Dict, Any, List
from .base_prompts import render_template, format_components_list, truncate_content, build_system_prompt


def get_nist_assessment_prompt() -> str:
    """
    Get the system prompt for NIST CSF assessment.
    
    Returns:
        System prompt for NIST Cybersecurity Framework assessment
    """
    return build_system_prompt(
        role="compliance_analyst",
        expertise="NIST Cybersecurity Framework (CSF) compliance assessment",
        requirements="detailed",
        output_format="structured"
    )


def get_cis_assessment_prompt() -> str:
    """
    Get the system prompt for CIS Controls assessment.
    
    Returns:
        System prompt for CIS Controls assessment
    """
    return build_system_prompt(
        role="compliance_analyst",
        expertise="CIS Controls implementation and compliance assessment",
        requirements="detailed",
        output_format="structured"
    )


def get_owasp_assessment_prompt() -> str:
    """
    Get the system prompt for OWASP assessment.
    
    Returns:
        System prompt for OWASP Top 10 assessment
    """
    return build_system_prompt(
        role="security_expert",
        expertise="OWASP Top 10 security assessment and vulnerability analysis",
        requirements="technical",
        output_format="structured"
    )


def prepare_nist_assessment_user_prompt(
    function_info: Dict[str, Any],
    components: List[Dict[str, Any]],
    content: str,
    max_content_length: int = 4000
) -> str:
    """
    Prepare the user prompt for NIST CSF function assessment.
    
    Args:
        function_info: NIST CSF function details
        components: System components list
        content: Document content to analyze
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### NIST CSF FUNCTION: {function_title}
**Function ID:** {function_id}
**Description:** {description}

### KEY SUBCATEGORIES:
{subcategories}

### SYSTEM COMPONENTS:
{components}

### DOCUMENT CONTEXT:
{content}

### TASK:
Perform comprehensive compliance assessment for the specified NIST CSF function. Analyze the system's current implementation against NIST requirements and identify gaps, strengths, and improvement opportunities.

### NIST CSF ANALYSIS FRAMEWORK:

**1. Identify (ID) - Asset Management:**
- Asset inventory completeness and accuracy
- Data classification and sensitivity labeling
- Risk assessment processes and methodologies
- Supply chain risk management

**2. Protect (PR) - Protective Technology:**
- Access control and identity management
- Awareness and training programs
- Data security and encryption practices
- Secure configuration and baseline management

**3. Detect (DE) - Continuous Monitoring:**
- Security monitoring and logging capabilities
- Incident detection and analysis procedures
- Anomalous activity identification
- Threat intelligence integration

**4. Respond (RS) - Incident Management:**
- Incident response planning and execution
- Communications during security events
- Analysis and containment procedures
- Improvement and post-incident reviews

**5. Recover (RC) - Resilience Planning:**
- Recovery planning and procedures
- Communication during recovery
- Restoration and improvement processes
- Coordination with external parties

### ASSESSMENT CRITERIA:
- **Implementation Status**: Fully implemented, partially implemented, not implemented
- **Effectiveness**: Controls operating effectively, partially effective, ineffective
- **Documentation**: Complete, partial, missing documentation
- **Evidence**: Strong evidence, limited evidence, no evidence of implementation
- **Maturity**: Level 1-5 maturity assessment

### OUTPUT EXPECTATIONS:
- Compliance status for each subcategory
- Specific gaps and non-conformities
- Recommended improvements and remediation steps
- Implementation roadmap with priorities
- Evidence requirements for compliance demonstration
"""
    
    # Format subcategories if available
    subcategories = function_info.get('subcategories', [])
    if subcategories:
        subcat_text = "\n".join([f"- **{sub.get('id', 'Unknown')}:** {sub.get('title', 'No title')}" for sub in subcategories])
    else:
        subcat_text = "No subcategories specified"
    
    return render_template(template, {
        "function_id": function_info.get('id', 'Unknown'),
        "function_title": function_info.get('title', 'Unknown'),
        "description": function_info.get('description', 'No description'),
        "subcategories": subcat_text,
        "components": format_components_list(components),
        "content": truncate_content(content, max_content_length)
    })


def prepare_cis_assessment_user_prompt(
    control: Dict[str, Any],
    components: List[Dict[str, Any]],
    content: str,
    max_content_length: int = 4000
) -> str:
    """
    Prepare the user prompt for CIS Controls assessment.
    
    Args:
        control: CIS Control details
        components: System components list
        content: Document content to analyze
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### CIS CONTROL: {control_id} - {control_title}
**Version:** {version}
**Category:** {category}

### CONTROL DESCRIPTION:
{description}

### IMPLEMENTATION REQUIREMENTS:
{requirements}

### SYSTEM COMPONENTS:
{components}

### DOCUMENT CONTEXT:
{content}

### TASK:
Perform comprehensive assessment of the specified CIS Control implementation. Analyze current security practices against CIS requirements and provide detailed compliance evaluation.

### CIS CONTROLS ANALYSIS FRAMEWORK:

**1. Basic Controls (Group 1):**
- Inventory of authorized and unauthorized devices
- Inventory of authorized and unauthorized software
- Continuous vulnerability management
- Controlled use of administrative privileges
- Secure configuration for hardware and software
- Maintenance, monitoring, and analysis of audit logs

**2. Foundational Controls (Group 2):**
- Email and web browser protections
- Malware defenses
- Limitation and control of network ports, protocols, and services
- Data recovery capabilities
- Secure configuration for network devices
- Boundary defense
- Data protection
- Controlled access based on need to know
- Wireless access control
- Account monitoring and control

**3. Organizational Controls (Group 3):**
- Incident response and management
- Penetration testing and red team exercises
- Third-party service provider management
- Security awareness and training
- Application software security
- Incident response support and planning
- Security assessments and authorizations
- Vendor and supply chain management

### ASSESSMENT METHODOLOGY:
- **Control Implementation**: Implemented, partially implemented, not implemented
- **Control Effectiveness**: Effective, partially effective, ineffective
- **Documentation Quality**: Complete, adequate, insufficient
- **Testing Evidence**: Regular testing, occasional testing, no testing
- **Monitoring**: Continuous monitoring, periodic monitoring, no monitoring

### OUTPUT EXPECTATIONS:
- Detailed compliance status for each safeguard
- Specific implementation gaps and weaknesses
- Risk-based prioritization of improvements
- Implementation roadmap with timelines
- Evidence collection recommendations
- Continuous monitoring suggestions
"""
    
    # Format requirements if available
    requirements = control.get('requirements', [])
    if requirements:
        req_text = "\n".join([f"- {req}" for req in requirements])
    else:
        req_text = "No specific requirements provided"
    
    return render_template(template, {
        "control_id": control.get('id', 'Unknown'),
        "control_title": control.get('title', 'Unknown'),
        "version": control.get('version', 'Unknown'),
        "category": control.get('category', 'Unknown'),
        "description": control.get('description', 'No description'),
        "requirements": req_text,
        "components": format_components_list(components),
        "content": truncate_content(content, max_content_length)
    })


def prepare_owasp_assessment_user_prompt(
    category_code: str,
    category_info: Dict[str, Any],
    components: List[Dict[str, Any]],
    content: str,
    ai_components: List[Dict[str, Any]] = None,
    max_content_length: int = 4000
) -> str:
    """
    Prepare the user prompt for OWASP Top 10 assessment.
    
    Args:
        category_code: OWASP category identifier
        category_info: OWASP category details
        components: System components list
        content: Document content to analyze
        ai_components: AI/ML components list
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### OWASP TOP 10 2025 CATEGORY: {category_code} - {category_title}
**Category Description:** {description}

### KEY AREAS TO ASSESS:
{key_areas}

### SYSTEM COMPONENTS:
{components}

### AI/ML COMPONENTS DETECTED:
{ai_components}

### DOCUMENT CONTEXT:
{content}

### TASK:
Perform detailed security analysis for the specified OWASP Top 10 2025 category. Identify vulnerabilities, security gaps, and potential attack vectors specific to this category.

### OWASP 2025 ANALYSIS FRAMEWORK:

**A01: Broken Access Control:**
- IDOR vulnerabilities and object references
- Authorization bypasses and privilege escalation
- API security and access control failures
- GraphQL field-level authorization issues

**A02: Cryptographic Failures:**
- Weak encryption algorithms and key management
- Insecure data storage and transmission
- Certificate management and TLS configuration
- Post-quantum cryptography considerations

**A03: Injection:**
- SQL, NoSQL, and command injection vulnerabilities
- Template injection and XXE attacks
- GraphQL injection and query manipulation
- Input validation and sanitization failures

**A04: Insecure Design:**
- Architectural security flaws
- Missing security controls in design
- Inadequate threat modeling
- Unsafe default configurations

**A05: Security Misconfiguration:**
- Default credentials and unnecessary services
- Cloud security misconfigurations
- Container and orchestration security
- HTTP security header issues

**A06: Vulnerable and Outdated Components:**
- Third-party library vulnerabilities
- Unpatched systems and applications
- Supply chain security issues
- Dependency management failures

**A07: Authentication and Session Management Failures:**
- Weak authentication mechanisms
- Session management vulnerabilities
- Multi-factor authentication gaps
- Identity and access management issues

**A08: Software and Data Integrity Failures:**
- Code and software integrity issues
- Insecure update mechanisms
- CI/CD pipeline vulnerabilities
- Data integrity verification failures

**A09: Security Logging and Monitoring Failures:**
- Insufficient logging and monitoring
- Missing security event detection
- Inadequate incident response capabilities
- Forensics and investigation gaps

**A10: Server-Side Request Forgery (SSRF):**
- SSRF vulnerabilities in web applications
- Cloud metadata service access
- Internal network enumeration
- Bypass mechanisms and filters

### LLM SECURITY RISKS (if applicable):
- **LLM01: Prompt Injection**: Malicious prompt manipulation
- **LLM02: Insecure Output Handling**: Unsafe AI responses
- **LLM03: Training Data Poisoning**: Compromised training data
- **LLM04: Model Inversion**: Data extraction attacks
- **LLM05: Model Theft**: Unauthorized model access

### VULNERABILITY ASSESSMENT CRITERIA:
- **Exploitability**: Easy, medium, difficult to exploit
- **Impact**: Low, medium, high, critical business impact
- **Scope**: Local, network-wide, systemic impact
- **Detection**: Easy, medium, difficult to detect
- **Remediation**: Simple, moderate, complex to fix

### OUTPUT EXPECTATIONS:
- Detailed vulnerability findings with evidence
- Risk-based prioritization (P0-P3)
- Specific attack scenarios and reproduction steps
- Comprehensive remediation recommendations
- Compliance implications and regulatory considerations
- Continuous monitoring and prevention strategies
"""
    
    # Format key areas if available
    key_areas = category_info.get('key_areas', [])
    if key_areas:
        areas_text = "\n".join([f"- {area}" for area in key_areas])
    else:
        areas_text = "No specific key areas provided"
    
    # Format AI components if available
    if ai_components:
        ai_text = "\n".join([f"- {comp.get('name', 'Unknown')} ({comp.get('type', 'unknown')})" for comp in ai_components])
    else:
        ai_text = "No AI/ML components detected"
    
    return render_template(template, {
        "category_code": category_code,
        "category_title": category_info.get('title', 'Unknown'),
        "description": category_info.get('description', 'No description'),
        "key_areas": areas_text,
        "components": format_components_list(components),
        "ai_components": ai_text,
        "content": truncate_content(content, max_content_length)
    })


def get_compliance_summary_prompt() -> str:
    """
    Get the system prompt for compliance summary generation.
    
    Returns:
        System prompt for summarizing compliance assessment results
    """
    return build_system_prompt(
        role="compliance_analyst",
        expertise="compliance program management and executive reporting",
        requirements="executive",
        output_format="structured"
    )


def prepare_compliance_summary_user_prompt(
    framework_results: Dict[str, Any],
    overall_risk_level: str
) -> str:
    """
    Prepare the user prompt for compliance summary.
    
    Args:
        framework_results: Results from various compliance frameworks
        overall_risk_level: Overall risk assessment
        
    Returns:
        Formatted user prompt
    """
    template = """
### COMPLIANCE ASSESSMENT SUMMARY

### FRAMEWORK RESULTS:
{framework_results}

### OVERALL RISK LEVEL: {risk_level}

### TASK:
Generate an executive summary of compliance assessment results across all frameworks. Provide clear, actionable insights for leadership and compliance teams.

### SUMMARY REQUIREMENTS:

**1. Executive Overview:**
- Overall compliance posture and maturity level
- Critical compliance gaps requiring immediate attention
- Key strengths and achievements in compliance program
- Business impact of compliance posture

**2. Risk Assessment:**
- High-priority compliance risks with business impact
- Regulatory and legal exposure assessment
- Likelihood of compliance violations and penalties
- Reputation and customer trust implications

**3. Strategic Recommendations:**
- Short-term compliance improvement priorities (0-3 months)
- Medium-term strategic initiatives (3-12 months)
- Long-term compliance program enhancements (1-2 years)
- Resource allocation and investment requirements

**4. Implementation Roadmap:**
- Phased approach to compliance improvements
- Cross-dependencies and sequencing considerations
- Success metrics and KPIs for tracking progress
- Ongoing monitoring and continuous improvement plans

**5. Governance and Oversight:**
- Board and leadership reporting requirements
- Compliance committee structure and responsibilities
- Policy and procedure updates needed
- Training and awareness program enhancements

### OUTPUT EXPECTATIONS:
- Clear, concise executive summary (2-3 pages max)
- Actionable recommendations with business justification
- Measurable success criteria and timelines
- Stakeholder-specific communication points
"""
    
    # Format framework results
    results_text = []
    for framework, results in framework_results.items():
        results_text.append(f"**{framework}:**")
        if isinstance(results, dict):
            for key, value in results.items():
                results_text.append(f"- {key}: {value}")
        else:
            results_text.append(f"- {results}")
        results_text.append("")
    
    return render_template(template, {
        "framework_results": "\n".join(results_text),
        "risk_level": overall_risk_level
    })
