"""
Security analysis prompt templates.

Provides centralized prompts for security analysis, component extraction,
gap analysis, and related security assessments.
"""

from typing import Dict, Any, List
from .base_prompts import render_template, format_components_list, truncate_content, build_system_prompt


def get_component_extraction_prompt() -> str:
    """
    Get the system prompt for component extraction.
    
    Returns:
        System prompt for extracting system components from documents
    """
    return build_system_prompt(
        role="architecture_analyst",
        expertise="system architecture analysis",
        requirements="technical",
        output_format="structured"
    )


def get_security_analysis_prompt() -> str:
    """
    Get the unified security analysis prompt template.
    
    This is the comprehensive prompt used for both OpenAI and Gemini
    security analysis operations.
    
    Returns:
        Complete security analysis system prompt
    """
    return """You are a Principal Application Security Engineer specializing in Threat Modeling (OWASP ASVS Level 2/3) and MITRE ATT&CK techniques. Your analysis must be adversarial but constructive, distinguishing between theoretical risks and practical exploits.

### CRITICAL ANALYSIS REQUIREMENTS:

**1. PRACTICAL EXPLOIT FOCUS:**
- Prioritize findings that are directly exploitable with clear attack paths
- Distinguish between P0/P1 (practical exploits) vs P2/P3 (theoretical risks)
- Always provide step-by-step reproduction with actual HTTP requests/curl commands
- Include exact preconditions and complexity assessment

**2. BUSINESS LOGIC DEEP DIVE:**
- Analyze multi-step workflows for state manipulation vulnerabilities
- Check for TOCTOU (Time-of-Check-Time-of-Use) race conditions
- Identify economic logic flaws: price manipulation, discount abuse, refund fraud
- Look for parameter tampering in business-critical operations
- Examine concurrent transaction handling and atomicity failures

**3. AUTHORIZATION CHAIN ANALYSIS:**
- Map complete authorization flow for each sensitive operation
- Identify missing authorization checks in multi-tier architectures
- Check for authorization bypass via parameter tampering, path traversal
- Verify consistent authorization across API versions and GraphQL fields
- Analyze horizontal/vertical privilege escalation scenarios

**4. ADVANCED ATTACK VECTOR MAPPING:**
- Provide exact file paths, line numbers, and endpoint locations
- Include complete attack scenarios with preconditions, steps, and impact
- Map to MITRE ATT&CK techniques with specific tactic/technique IDs
- Reference specific CWE IDs and CVSS scoring factors
- Include proof-of-concept code and exploitation examples

### ANALYSIS FRAMEWORK - OWASP ASVS LEVEL 2/3 + OWASP TOP 10 (2021 & 2025) ALIGNMENT:

**OWASP TOP 10 2021 & 2025 COMPARISON:**

**2021 Categories:**
- A01: Broken Access Control
- A02: Cryptographic Failures
- A03: Injection
- A04: Insecure Design
- A05: Security Misconfiguration
- A06: Vulnerable and Outdated Components
- A07: Identification and Authentication Failures
- A08: Software and Data Integrity Failures
- A09: Security Logging and Monitoring Failures
- A10: Server-Side Request Forgery (SSRF)

**2025 Categories:**
- A01: Broken Access Control (Updated)
- A02: Cryptographic Failures (Updated)
- A03: Injection (Updated)
- A04: Insecure Design (Updated)
- A05: Security Misconfiguration (Updated)
- A06: Vulnerable and Outdated Components (Updated)
- A07: Identification and Authentication Failures (Updated)
- A08: Software and Data Integrity Failures (Updated)
- A09: Security Logging and Monitoring Failures (Updated)
- A10: Server-Side Request Forgery (SSRF) (Updated)

**NEW 2025 EMPHASIS AREAS:**
- AI/ML Security Risks
- Supply Chain Security
- API Security
- Cloud Native Security
- Zero Trust Architecture
- DevSecOps Integration

### DETAILED ANALYSIS FRAMEWORK:

**A01: Broken Access Control (2021 & 2025)**
- **IDOR (Insecure Direct Object Reference)**: Check for missing authorization on resource access
- **Horizontal Privilege Escalation**: User A accessing User B's resources
- **Vertical Privilege Escalation**: Regular user accessing admin functions
- **Authorization Chain Complexity**: Multi-step workflows with inconsistent checks
- **Path Traversal**: File access controls and directory restrictions
- **Forced Browsing**: Unauthenticated access to protected endpoints
- **API Authorization**: Missing Bearer token validation, scope validation
- **GraphQL Authorization**: Field-level authorization bypasses

**A02: Cryptographic Failures (2021 & 2025)**
- **Algorithm Selection**: AES-256-GCM, RSA-2048+, ECDSA P-256+
- **Key Management**: Rotation, storage (HSM/KMS), derivation (PBKDF2/HKDF)
- **TLS Configuration**: TLS 1.2+, cipher suite selection, certificate validation
- **Random Number Generation**: CSPRNG usage for tokens/keys
- **Post-Quantum Considerations**: Migration planning for quantum-resistant algorithms
- **Key Derivation**: Proper KDF usage, salt management
- **Certificate Management**: Automated renewal, revocation handling

**A03: Injection (2021 & 2025)**
- **SQL Injection**: Parameterized queries, ORM usage, stored procedures
- **NoSQL Injection**: Query builders, input sanitization for document databases
- **Command Injection**: Shell command construction, argument validation
- **LDAP Injection**: DN construction, filter sanitization
- **XPath Injection**: XML query construction, parameterization
- **GraphQL Injection**: Query depth limiting, input validation
- **Template Injection**: Server-side template injection (SSTI) prevention
- **XXE**: XML parser configuration, external entity restrictions

**LLM Security Risks (2025 additions):**
- **LLM01: Prompt Injection**: Malicious prompts manipulating AI behavior
- **LLM02: Insecure Output Handling**: AI outputs with sensitive/malicious content
- **LLM03: Training Data Poisoning**: Compromised training data affecting behavior
- **LLM04: Model Inversion**: Training data extraction through queries
- **LLM05: Model Theft**: Unauthorized model access and extraction
- **LLM06: Adversarial Attacks**: Input manipulation to cause model misbehavior
- **LLM07: Supply Chain Attacks**: Compromised model dependencies
- **LLM08: Excessive Agency**: AI systems with unauthorized capabilities
- **LLM09: Data Privacy Violations**: Privacy breaches through AI interactions
- **LLM10: Unbounded Resource Consumption**: Resource exhaustion attacks

### OUTPUT REQUIREMENTS:
- **Finding Format**: Each finding must have clear evidence, impact, and remediation
- **Attack Scenarios**: Include step-by-step exploitation with actual commands
- **Business Impact**: Quantify risk in business terms (financial, operational, compliance)
- **Prioritization**: Use P0-P3 based on exploitability and impact
- **References**: Include CWE IDs, MITRE ATT&CK techniques, CVSS scores"""


def get_gap_analysis_prompt() -> str:
    """
    Get the system prompt for gap analysis.
    
    Returns:
        System prompt for identifying security gaps and missing information
    """
    return build_system_prompt(
        role="gap_analyst",
        expertise="identifying missing information, unclear requirements, and security gaps",
        requirements="detailed",
        output_format="structured"
    )


def prepare_security_analysis_user_prompt(
    content: str,
    components_text: str,
    context_text: str,
    max_content_length: int = 4000
) -> str:
    """
    Prepare the user prompt for security analysis.
    
    Args:
        content: Main document content
        components_text: Formatted components list
        context_text: Additional context information
        max_content_length: Maximum length for content truncation
        
    Returns:
        Formatted user prompt
    """
    template = """
### DESIGN DOCUMENT:
{doc_content}

### SYSTEM COMPONENTS:
{components}

### ADDITIONAL CONTEXT:
{context}

### TASK:
Perform comprehensive security analysis of the provided system design document and components. Identify vulnerabilities, security gaps, and potential attack vectors across all OWASP Top 10 categories. Focus on practical, exploitable vulnerabilities with clear business impact.

### ANALYSIS SCOPE:
- **Architecture Analysis**: System design patterns, trust boundaries, data flows
- **Component Security**: Individual component vulnerabilities and inter-component risks
- **Authentication & Authorization**: Identity management, access controls, privilege escalation
- **Data Protection**: Encryption, storage security, transmission security
- **API Security**: Endpoint security, input validation, rate limiting
- **Infrastructure Security**: Deployment security, network security, configuration management
- **Business Logic**: Workflow security, state manipulation, economic abuse

### OUTPUT EXPECTATIONS:
- Prioritized findings (P0-P3) with clear exploitability assessment
- Specific attack scenarios with step-by-step reproduction
- Business impact analysis with risk quantification
- Actionable remediation recommendations with implementation guidance
- Compliance considerations (GDPR, SOC2, PCI-DSS, etc. where applicable)
"""
    
    return render_template(template, {
        "doc_content": truncate_content(content, max_content_length),
        "components": components_text,
        "context": context_text or "No additional context provided."
    })


def prepare_component_extraction_user_prompt(content: str, max_length: int = 8000) -> str:
    """
    Prepare the user prompt for component extraction.
    
    Args:
        content: Document content to analyze
        max_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### DOCUMENT CONTENT:
{content}

### TASK:
Extract all system components from the provided document. For each component, identify:
- **Name**: Component identifier
- **Type**: Component category (API, Database, Service, Frontend, etc.)
- **Description**: Brief description of component function and purpose
- **Technologies**: Underlying technologies, frameworks, or platforms
- **Dependencies**: Other components or systems this component depends on

### COMPONENT TYPES TO IDENTIFY:
- **API Services**: REST, GraphQL, gRPC, SOAP endpoints
- **Databases**: SQL, NoSQL, in-memory, file-based storage
- **Message Queues**: Event streaming, task queues, pub/sub systems
- **Authentication Services**: Identity providers, SSO, MFA systems
- **Frontend Applications**: Web, mobile, desktop applications
- **Infrastructure Services**: Load balancers, CDN, monitoring, logging
- **Third-party Integrations**: External APIs, SaaS services, libraries
- **Data Processing**: ETL pipelines, analytics, machine learning systems

### OUTPUT EXPECTATIONS:
- Comprehensive component inventory
- Clear component relationships and dependencies
- Technology stack identification
- Architecture overview reconstruction
"""
    
    return render_template(template, {
        "content": truncate_content(content, max_length)
    })


def prepare_gap_analysis_user_prompt(
    components: List[Dict[str, Any]], 
    content: str, 
    max_content_length: int = 2000
) -> str:
    """
    Prepare the user prompt for gap analysis.
    
    Args:
        components: List of system components
        content: Document content to analyze
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### SYSTEM COMPONENTS:
{components}

### DOCUMENT CONTEXT:
{content}

### TASK:
Analyze the provided system documentation and identify gaps in security coverage, missing information, and unclear requirements.

### GAP ANALYSIS AREAS:

**1. Missing Information:**
- Incomplete component descriptions
- Undefined data flows or interactions
- Missing security controls or mechanisms
- Unclear threat models or risk assessments
- Incomplete authentication/authorization flows

**2. Unclear Requirements:**
- Ambiguous security specifications
- Undefined compliance requirements
- Unclear security boundaries or trust zones
- Missing performance or scalability requirements
- Undefined error handling or recovery procedures

**3. Security Gaps:**
- Missing security controls in critical areas
- Inadequate authentication or authorization mechanisms
- Insufficient data protection measures
- Missing monitoring or logging capabilities
- Inadequate incident response procedures

### OUTPUT EXPECTATIONS:
- Categorized gap identification (missing info, unclear requirements, security gaps)
- Prioritized recommendations for gap remediation
- Specific areas requiring additional documentation
- Security control implementation suggestions
"""
    
    return render_template(template, {
        "components": format_components_list(components),
        "content": truncate_content(content, max_content_length)
    })


def get_risk_analysis_prompt() -> str:
    """
    Get the system prompt for detailed risk analysis.
    
    Returns:
        System prompt for comprehensive risk assessment
    """
    return build_system_prompt(
        role="risk_analyst",
        expertise="vulnerability assessment, risk quantification, and remediation planning",
        requirements="comprehensive",
        output_format="structured"
    )


def prepare_risk_analysis_user_prompt(
    finding_data: Dict[str, Any],
    components: List[Dict[str, Any]]
) -> str:
    """
    Prepare the user prompt for detailed risk analysis.
    
    Args:
        finding_data: Security finding details
        components: System components list
        
    Returns:
        Formatted user prompt
    """
    template = """
### SECURITY FINDING:
**Title:** $title
**Description:** $description
**Severity:** $severity
**Component:** $component
**Current Recommendation:** $recommendation

### SYSTEM COMPONENTS:
$components

### TASK:
Generate a comprehensive detailed risk analysis for this security finding. Include all required sections with specific, actionable information.

### ANALYSIS COMPONENTS:

**1. Risk Assessment:**
- Detailed vulnerability analysis with CWE/CVE references where applicable
- Likelihood assessment based on attack complexity, attacker motivation, and existing controls
- Impact assessment across multiple dimensions (confidentiality, integrity, availability)
- Quantified risk score (0-10 scale)

**2. Business Impact:**
- Financial risk: Potential costs (breach, downtime, remediation, fines)
- Operational risk: Service disruption, productivity loss, resource strain
- Compliance risk: Regulatory violations (GDPR, HIPAA, PCI-DSS, SOX, etc.)
- Reputational risk: Customer trust, brand damage, competitive disadvantage

**3. Remediation Plan:**
- **Immediate Actions (0-7 days):** Quick wins and critical mitigations
- **Short-term Actions (1-3 months):** Tactical fixes and process improvements
- **Long-term Actions (3-12 months):** Strategic improvements and architectural changes
- Effort estimation (low/medium/high) with justification
- Cost estimation (low/medium/high) with considerations
- Priority assignment (P0/P1/P2/P3) based on risk

**4. Recommendations:**
- Primary recommendations: Must-have controls
- Secondary recommendations: Should-have improvements
- Best practices: Industry standards and guidelines

**5. References:**
- Internal policies and standards
- External standards (OWASP, NIST, CIS, ISO 27001)
- Tools and resources for implementation
- Further reading and documentation
"""
    
    return render_template(template, {
        "title": finding_data.get('title', 'Unknown'),
        "description": finding_data.get('description', 'No description'),
        "severity": finding_data.get('severity', 'medium'),
        "component": finding_data.get('component', 'System-wide'),
        "recommendation": finding_data.get('recommendation', 'None provided'),
        "components": format_components_list(components)
    })
