"""
Threat modeling prompt templates.

Provides centralized prompts for STRIDE, PASTA, DREAD, and other
threat modeling frameworks.
"""

from typing import Dict, Any, List
from .base_prompts import render_template, format_components_list, truncate_content, build_system_prompt


def get_stride_threat_prompt() -> str:
    """
    Get the system prompt for STRIDE threat modeling.
    
    Returns:
        System prompt for STRIDE framework threat analysis
    """
    return build_system_prompt(
        role="threat_modeler",
        expertise="STRIDE threat modeling and comprehensive threat analysis",
        requirements="detailed",
        output_format="structured"
    )


def get_pasta_threat_prompt() -> str:
    """
    Get the system prompt for PASTA threat modeling.
    
    Returns:
        System prompt for PASTA framework threat analysis
    """
    return build_system_prompt(
        role="threat_modeler",
        expertise="PASTA threat modeling methodology and business risk assessment",
        requirements="comprehensive",
        output_format="structured"
    )


def get_dread_threat_prompt() -> str:
    """
    Get the system prompt for DREAD threat modeling.
    
    Returns:
        System prompt for DREAD framework threat analysis
    """
    return build_system_prompt(
        role="threat_modeler",
        expertise="DREAD threat modeling and risk quantification",
        requirements="technical",
        output_format="structured"
    )


def prepare_stride_threat_user_prompt(
    components: List[Dict[str, Any]],
    content: str,
    max_content_length: int = 3000
) -> str:
    """
    Prepare the user prompt for STRIDE threat modeling.
    
    Args:
        components: System components list
        content: Document content to analyze
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### SYSTEM COMPONENTS:
{components}

### DESIGN DOCUMENT CONTEXT:
{content}

### TASK:
Perform comprehensive STRIDE threat modeling. Identify the most significant threats for each STRIDE category, focusing on realistic attack scenarios with detailed analysis.

### STRIDE FRAMEWORK ANALYSIS:

**S - SPOOFING:** Identity falsification, authentication bypass, credential theft
- **Focus Areas**: Authentication mechanisms, identity management, credential storage
- **Common Attacks**: Credential stuffing, man-in-the-middle, session hijacking
- **Analysis Points**: Weak authentication, credential leakage, identity validation failures

**T - TAMPERING:** Data modification, integrity violations, unauthorized changes
- **Focus Areas**: Data integrity, modification controls, validation mechanisms
- **Common Attacks**: Data injection, parameter tampering, state manipulation
- **Analysis Points**: Input validation, data integrity checks, authorization bypasses

**R - REPUDIATION:** Denial of actions, non-repudiation failures, audit log manipulation
- **Focus Areas**: Audit trails, logging mechanisms, non-repudiation controls
- **Common Attacks**: Log tampering, evidence destruction, action denial
- **Analysis Points**: Logging completeness, audit trail integrity, accountability gaps

**I - INFORMATION DISCLOSURE:** Unauthorized data access, privacy breaches, data leakage
- **Focus Areas**: Data confidentiality, access controls, privacy protections
- **Common Attacks**: Data exfiltration, unauthorized access, privacy violations
- **Analysis Points**: Access control failures, data leakage points, privacy breaches

**D - DENIAL OF SERVICE:** Service disruption, resource exhaustion, availability attacks
- **Focus Areas**: Service availability, resource management, resilience controls
- **Common Attacks**: Resource exhaustion, service flooding, availability attacks
- **Analysis Points**: Resource limits, availability controls, resilience mechanisms

**E - ELEVATION OF PRIVILEGE:** Unauthorized privilege escalation, access control bypass
- **Focus Areas**: Privilege management, access control, authorization boundaries
- **Common Attacks**: Privilege escalation, authorization bypass, lateral movement
- **Analysis Points**: Privilege boundaries, escalation paths, authorization failures

### THREAT ANALYSIS REQUIREMENTS:

**1. Detailed Description:**
- Explain the threat scenario, how it could occur, and what makes it possible
- Include technical details about attack vectors and exploitation methods
- Describe preconditions and dependencies for successful exploitation

**2. Attack Vector:**
- Specific technical steps an attacker would take to exploit the threat
- Include tools, techniques, and procedures (TTPs) used in the attack
- Map to MITRE ATT&CK techniques where applicable

**3. Business Impact:**
- Real-world consequences (financial, operational, reputational, compliance)
- Quantify potential damage and business disruption
- Consider regulatory and legal implications

**4. Likelihood Assessment:**
- Based on attack complexity, attacker motivation, and existing controls
- Consider threat actor capabilities and attack surface exposure
- Assess probability of successful exploitation

**5. Impact Assessment:**
- Based on data sensitivity, system criticality, and blast radius
- Consider cascading effects and system interdependencies
- Evaluate recovery time and cost implications

**6. Mitigation Strategy:**
- Specific, actionable controls with implementation guidance
- Include both preventive and detective controls
- Consider cost-benefit analysis and implementation priorities

### OUTPUT EXPECTATIONS:
- Comprehensive threat inventory across all STRIDE categories
- Risk-based prioritization of threats (likelihood × impact)
- Detailed attack scenarios with step-by-step exploitation
- Specific mitigation strategies with implementation guidance
- Business impact analysis with risk quantification
"""
    
    return render_template(template, {
        "components": format_components_list(components),
        "content": truncate_content(content, max_content_length)
    })


def prepare_pasta_threat_user_prompt(
    components: List[Dict[str, Any]],
    content: str,
    max_content_length: int = 3000
) -> str:
    """
    Prepare the user prompt for PASTA threat modeling.
    
    Args:
        components: System components list
        content: Document content to analyze
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### SYSTEM COMPONENTS:
{components}

### DESIGN DOCUMENT CONTEXT:
{content}

### TASK:
Perform PASTA (Process for Attack Simulation and Threat Analysis) threat modeling. Focus on business risk assessment and attacker-centric analysis.

### PASTA METHODOLOGY PHASES:

**Phase 1: Define Business Objectives**
- Identify critical business processes and functions
- Determine business impact tolerance and risk appetite
- Map business objectives to technical implementations

**Phase 2: Define Technical Scope**
- Identify application boundaries and trust zones
- Map data flows and component interactions
- Define technical architecture and implementation details

**Phase 3: Decompose Application**
- Analyze application architecture and data flows
- Identify attack surfaces and entry points
- Map security controls and protection mechanisms

**Phase 4: Threat Analysis (Attacker-Centric)**
- Identify attacker motivations and capabilities
- Analyze attack scenarios from attacker perspective
- Assess threat agent characteristics and attack patterns

**Phase 5: Vulnerability and Weakness Analysis**
- Identify technical vulnerabilities and security weaknesses
- Assess exploitability and attack complexity
- Map vulnerabilities to specific attack scenarios

**Phase 6: Attack Modeling and Simulation**
- Model end-to-end attack scenarios
- Simulate attacker behavior and decision-making
- Assess attack success probability and impact

**Phase 7: Risk Management and Treatment**
- Analyze business impact and risk levels
- Develop risk treatment strategies and controls
- Create remediation roadmap and implementation plan

### ATTACKER-CENTRIC ANALYSIS:

**Threat Agent Profiles:**
- **External Attackers**: Motivated by financial gain, data theft, disruption
- **Insider Threats**: Motivated by revenge, financial gain, ideology
- **Competitors**: Motivated by intellectual property theft, competitive advantage
- **Nation-State Actors**: Motivated by espionage, infrastructure disruption

**Attack Scenarios:**
- **Data Breach**: Unauthorized access and exfiltration of sensitive data
- **Service Disruption**: Denial of service and availability attacks
- **Financial Fraud**: Transaction manipulation and financial theft
- **Reputation Damage**: Data leaks and public disclosure attacks

### BUSINESS RISK ASSESSMENT:

**Financial Impact:**
- Direct financial losses (theft, fines, remediation costs)
- Indirect costs (business disruption, customer loss)
- Regulatory penalties and compliance violations

**Operational Impact:**
- Service availability and business continuity
- Productivity loss and operational efficiency
- Customer satisfaction and trust implications

**Reputational Impact:**
- Brand damage and customer trust erosion
- Competitive disadvantage and market position
- Regulatory scrutiny and legal implications

### OUTPUT EXPECTATIONS:
- Business-focused threat analysis with attacker perspective
- Risk-based prioritization aligned with business objectives
- Detailed attack scenarios with business impact assessment
- Comprehensive remediation roadmap with implementation priorities
- Continuous monitoring and improvement recommendations
"""
    
    return render_template(template, {
        "components": format_components_list(components),
        "content": truncate_content(content, max_content_length)
    })


def prepare_dread_threat_user_prompt(
    components: List[Dict[str, Any]],
    content: str,
    max_content_length: int = 3000
) -> str:
    """
    Prepare the user prompt for DREAD threat modeling.
    
    Args:
        components: System components list
        content: Document content to analyze
        max_content_length: Maximum content length
        
    Returns:
        Formatted user prompt
    """
    template = """
### SYSTEM COMPONENTS:
{components}

### DESIGN DOCUMENT CONTEXT:
{content}

### TASK:
Perform DREAD threat modeling analysis. Quantify risks using the DREAD methodology and provide numerical risk scoring.

### DREAD METHODOLOGY:

**D - DAMAGE POTENTIAL** (1-10)
- **1-2 (Low)**: Minimal damage, easily recoverable
- **3-4 (Medium-Low)**: Limited damage, some recovery required
- **5-6 (Medium)**: Significant damage, substantial recovery effort
- **7-8 (Medium-High)**: Major damage, extensive recovery required
- **9-10 (High)**: Catastrophic damage, potentially unrecoverable

**R - REPRODUCIBILITY** (1-10)
- **1-2 (Low)**: Very difficult to reproduce, requires special conditions
- **3-4 (Medium-Low)**: Difficult to reproduce, specific circumstances needed
- **5-6 (Medium)**: Moderately reproducible, some expertise required
- **7-8 (Medium-High)**: Easily reproducible, minimal expertise needed
- **9-10 (High)**: Trivially reproducible, anyone can exploit

**E - EXPLOITABILITY** (1-10)
- **1-2 (Low)**: Requires expert knowledge, specialized tools
- **3-4 (Medium-Low)**: Requires technical expertise, some tools
- **5-6 (Medium)**: Requires some technical knowledge, common tools
- **7-8 (Medium-High)**: Minimal technical knowledge required
- **9-10 (High)**: No technical knowledge required, publicly available

**A - AFFECTED USERS** (1-10)
- **1-2 (Low)**: Very few users affected (single user, small group)
- **3-4 (Medium-Low)**: Small group of users affected (department level)
- **5-6 (Medium)**: Moderate user base affected (application level)
- **7-8 (Medium-High)**: Large user base affected (organization level)
- **9-10 (High)**: All users affected (system-wide, external users)

**D - DISCOVERABILITY** (1-10)
- **1-2 (Low)**: Very difficult to discover, requires insider knowledge
- **3-4 (Medium-Low)**: Difficult to discover, requires analysis
- **5-6 (Medium)**: Moderately discoverable, some investigation needed
- **7-8 (Medium-High)**: Easily discoverable, obvious vulnerabilities
- **9-10 (High)**: Publicly known, widely disclosed

### RISK CALCULATION:

**DREAD Score Formula:**
```
Risk Score = (Damage + Reproducibility + Exploitability + Affected Users + Discoverability) / 5
```

**Risk Classification:**
- **0-2.9**: Low Risk - Acceptable with monitoring
- **3.0-5.9**: Medium Risk - Requires mitigation
- **6.0-8.9**: High Risk - Requires immediate attention
- **9.0-10.0**: Critical Risk - Requires emergency action

### THREAT ANALYSIS REQUIREMENTS:

**1. Threat Identification:**
- Identify specific threats and vulnerabilities
- Map threats to system components and data flows
- Assess threat relevance and applicability

**2. DREAD Scoring:**
- Assign numerical scores (1-10) for each DREAD factor
- Provide justification for each score
- Calculate overall risk score and classification

**3. Attack Scenario:**
- Describe specific attack scenarios
- Include step-by-step exploitation process
- Identify required tools and expertise

**4. Impact Analysis:**
- Assess technical and business impact
- Consider direct and indirect consequences
- Evaluate recovery requirements

**5. Mitigation Strategies:**
- Recommend specific controls and countermeasures
- Prioritize based on risk scores
- Consider cost-benefit analysis

### OUTPUT EXPECTATIONS:
- Numerical DREAD scoring for each identified threat
- Risk-based prioritization with quantitative assessment
- Detailed threat analysis with attack scenarios
- Specific mitigation recommendations with risk reduction estimates
- Risk treatment plan with implementation priorities
"""
    
    return render_template(template, {
        "components": format_components_list(components),
        "content": truncate_content(content, max_content_length)
    })


def get_threat_synthesis_prompt() -> str:
    """
    Get the system prompt for threat synthesis and analysis.
    
    Returns:
        System prompt for synthesizing threats from multiple frameworks
    """
    return build_system_prompt(
        role="threat_modeler",
        expertise="threat synthesis and comprehensive risk assessment across multiple frameworks",
        requirements="comprehensive",
        output_format="structured"
    )


def prepare_threat_synthesis_user_prompt(
    stride_threats: List[Dict[str, Any]],
    pasta_threats: List[Dict[str, Any]],
    dread_threats: List[Dict[str, Any]],
    business_context: str
) -> str:
    """
    Prepare the user prompt for threat synthesis.
    
    Args:
        stride_threats: STRIDE framework analysis results
        pasta_threats: PASTA framework analysis results
        dread_threats: DREAD framework analysis results
        business_context: Business context and objectives
        
    Returns:
        Formatted user prompt
    """
    template = """
### BUSINESS CONTEXT:
{business_context}

### STRIDE THREAT ANALYSIS RESULTS:
{stride_results}

### PASTA THREAT ANALYSIS RESULTS:
{pasta_results}

### DREAD THREAT ANALYSIS RESULTS:
{dread_results}

### TASK:
Synthesize threat analysis results from multiple frameworks to create a comprehensive, unified threat assessment with prioritized risk management recommendations.

### SYNTHESIS METHODOLOGY:

**1. Threat Correlation:**
- Identify overlapping threats across frameworks
- Consolidate duplicate or similar threats
- Map framework-specific findings to unified threat taxonomy

**2. Risk Aggregation:**
- Combine risk scores from different methodologies
- Weight risks based on business impact and likelihood
- Create unified risk classification system

**3. Attack Path Analysis:**
- Identify multi-step attack scenarios
- Map attack chains across system components
- Assess cumulative risk and impact

**4. Business Impact Assessment:**
- Quantify business impact across all threat categories
- Assess financial, operational, and reputational risks
- Consider regulatory and compliance implications

**5. Prioritization Framework:**
- Develop unified risk scoring methodology
- Prioritize threats based on business risk
- Create risk treatment roadmap

### UNIFIED RISK CLASSIFICATION:

**Critical Risks (P0):**
- Immediate action required
- High business impact and likelihood
- Potential for catastrophic damage

**High Risks (P1):**
- Urgent action required
- Significant business impact
- High likelihood of exploitation

**Medium Risks (P2):**
- Timely action required
- Moderate business impact
- Medium likelihood of exploitation

**Low Risks (P3):**
- Monitor and address as resources allow
- Limited business impact
- Low likelihood of exploitation

### OUTPUT EXPECTATIONS:
- Unified threat inventory with consolidated risk scores
- Comprehensive risk assessment with business impact analysis
- Prioritized risk treatment roadmap with implementation timeline
- Specific mitigation strategies with effectiveness estimates
- Continuous monitoring and improvement recommendations
- Executive summary with key risk indicators
"""
    
    # Format results from each framework
    def format_threats(threats, framework_name):
        if not threats:
            return f"No {framework_name} threats identified"
        
        lines = [f"**{framework_name} Analysis:**"]
        for threat in threats[:10]:  # Limit to top 10 for readability
            lines.append(f"- **{threat.get('title', 'Unknown')}**: {threat.get('description', 'No description')[:100]}...")
            if 'risk_score' in threat:
                lines.append(f"  Risk Score: {threat['risk_score']}")
        return "\n".join(lines)
    
    return render_template(template, {
        "business_context": business_context or "No business context provided",
        "stride_results": format_threats(stride_threats, "STRIDE"),
        "pasta_results": format_threats(pasta_threats, "PASTA"),
        "dread_results": format_threats(dread_threats, "DREAD")
    })
