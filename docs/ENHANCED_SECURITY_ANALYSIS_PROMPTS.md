# Enhanced Security Analysis Prompts

## Overview
Updated the LLM system prompts to provide comprehensive, detailed security analysis with document summaries, detailed risk explanations, and actionable recommendations.

## Changes Made

### 1. Enhanced Security Analysis (`analyze_security`)

**Location:** `backend/app/services/llm_service.py`

**Key Features:**
- **Document Summary Generation:** Starts with comprehensive summary of input document including:
  - Purpose and scope of the system
  - Key technical components and interactions
  - Data flows and trust boundaries
  - Identified security controls

- **Context-Aware Analysis:** Accepts optional `context_chunks` parameter containing:
  - Internal Knowledge Base policies (INTERNAL_KB)
  - External ASVS standards (EXTERNAL_ASVS)
  - Custom knowledge sources

- **Detailed Findings Output:**
  - Clear explanation of security risk with business/technical impact
  - Attack scenarios where applicable
  - Source citations with exact quotes from context
  - Step-by-step remediation guidance
  - Configuration examples and code snippets
  - Estimated effort and business impact

**Model:** Upgraded to `gpt-4o` for better analysis quality

**Output Schema:**
```json
{
  "document_summary": {
    "purpose": "Brief description of system purpose",
    "scope": "System scope and boundaries",
    "key_components": ["component1", "component2"],
    "data_flows": ["flow description"],
    "existing_controls": ["control1", "control2"]
  },
  "findings": [
    {
      "title": "Short descriptive title",
      "description": "Detailed explanation with impact and attack scenarios",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "component": "affected component name or null",
      "source_type": "internal_mandatory|external_standard|best_practice",
      "source": {
        "type": "INTERNAL_KB|EXTERNAL_ASVS|null",
        "doc_title": "Title of the retrieved chunk or null",
        "url": "URL from metadata or null",
        "snippet": "Exact quote from the context or null"
      },
      "recommendation": "Detailed step-by-step remediation guidance",
      "code_snippet": "Optional code/config example",
      "estimated_effort": "low|medium|high",
      "business_impact": "Description of business impact"
    }
  ]
}
```

### 2. Enhanced Threat Analysis (`analyze_threats`)

**Location:** `backend/app/services/llm_service.py`

**Key Features:**
- **Comprehensive STRIDE Analysis:** Detailed threat modeling across all STRIDE categories
- **Detailed Threat Descriptions:** Including scenario, technical details, and why threat is possible
- **Attack Vector Analysis:** Step-by-step attack scenarios
- **Business Impact Assessment:** Real-world consequences (financial, operational, reputational, compliance)
- **Risk Scoring:** Likelihood × Impact calculation (1-10 scale)
- **Detection Methods:** How to detect each threat

**Model:** Upgraded to `gpt-4o` for better threat modeling

**Output Schema:**
```json
{
  "threats": [
    {
      "id": "unique_id",
      "category": "STRIDE category",
      "title": "Concise threat title",
      "description": "Detailed threat description with technical details",
      "component": "affected component name",
      "likelihood": "low|medium|high|very_high",
      "impact": "low|medium|high|critical",
      "risk_score": "1-10",
      "mitigation": "Detailed mitigation strategy with implementation steps",
      "attack_vector": "Step-by-step attack scenario",
      "affected_assets": ["list of affected assets"],
      "business_impact": "Description of business consequences",
      "prerequisites": ["What attacker needs"],
      "detection_methods": ["How to detect this threat"]
    }
  ]
}
```

### 3. Enhanced Detailed Risk Analysis (`generate_detailed_risk_analysis`)

**Location:** `backend/app/services/llm_service.py`

**Key Features:**
- **Comprehensive Risk Assessment:** Including CWE/CVE references, CVSS scoring
- **Multi-Dimensional Business Impact:**
  - Financial risk (breach costs, fines, downtime)
  - Operational risk (service disruption, productivity loss)
  - Compliance risk (GDPR, HIPAA, PCI-DSS, SOX violations)
  - Reputational risk (customer trust, brand damage)

- **Detailed Remediation Plan:**
  - Immediate Actions (0-7 days)
  - Short-term Actions (1-3 months)
  - Long-term Actions (3-12 months)
  - Effort and cost estimation with justification

- **Comprehensive Recommendations:**
  - Primary (must-have controls)
  - Secondary (should-have improvements)
  - Best practices (industry standards)

- **Rich References:**
  - Internal policies
  - External standards (OWASP, NIST, CIS, ISO 27001)
  - Tools and resources
  - Further reading

**Model:** Using `gpt-4o` for comprehensive analysis

**Method Signature Changed:**
```python
# Old
async def generate_detailed_risk_analysis(self, prompt: str, user_id: str = "default")

# New
async def generate_detailed_risk_analysis(self, finding_data: Dict[str, Any], components: List[Component], user_id: str = "default")
```

### 4. Context Collection in Analysis Service

**Location:** `backend/app/services/analysis_service.py`

**Key Features:**
- **Multi-Source Context Collection:**
  - Integration sources (Confluence, ASVS)
  - Custom knowledge sources
  - Vector database (if configured)

- **Intelligent Context Aggregation:**
  - Deduplication by title and URL
  - Relevance-based sorting
  - Top 15 most relevant chunks passed to LLM

- **Context Queries:**
  - "security requirements authentication authorization"
  - "encryption data protection"
  - "API security best practices"
  - "database security requirements"
  - "network security controls"

## Integration Points

### Analysis Flow
1. **Document Ingestion** → PII Redaction
2. **Component Extraction** → Pattern-based + LLM
3. **Context Collection** → Multi-source knowledge retrieval
4. **Security Analysis** → LLM with context chunks → Detailed findings with sources
5. **Threat Modeling** → Enhanced STRIDE analysis
6. **Detailed Risk Analysis** → Comprehensive risk assessment for P0/P1 findings
7. **Gap Analysis** → Missing controls identification
8. **Summary Generation** → Executive summary with risk overview

### Key Improvements
- **No Hallucinations:** Findings must cite sources from provided context
- **Document Summary:** Every analysis starts with comprehensive document summary
- **Detailed Explanations:** Each finding includes why it matters, business impact, and attack scenarios
- **Actionable Recommendations:** Step-by-step remediation with code examples
- **Source Attribution:** Clear citations with exact quotes from knowledge base
- **Risk Quantification:** Numerical risk scores and multi-dimensional impact analysis

## Configuration

### Environment Variables
- `TRACE_LLM=true` - Enable LLM request tracing
- `TRACE_LLM_CONTEXT=true` - Enable LLM context tracing (shows input content)
- `TRACE_SECURITY_REVIEW=true` - Enable security review tracing

### Model Selection
All enhanced prompts now use `gpt-4o` for better analysis quality:
- `analyze_security`: gpt-4o (was gpt-4o-mini)
- `analyze_threats`: gpt-4o (was gpt-4o-mini)
- `generate_detailed_risk_analysis`: gpt-4o (was gpt-4)

### Token Limits
- `analyze_security`: 4000 max tokens
- `analyze_threats`: 4000 max tokens
- `generate_detailed_risk_analysis`: 4000 max tokens

## Usage Example

The enhanced prompts are automatically used in the analysis flow. No code changes needed for API consumers.

```python
# Analysis service automatically:
# 1. Collects context from knowledge sources
# 2. Passes context to LLM for analysis
# 3. Generates detailed findings with sources
# 4. Creates comprehensive risk analysis for high-priority findings

response = await analysis_service.perform_analysis(
    analysis_id=analysis_id,
    document_id=document_id,
    analysis_type="security_review"
)

# Response includes:
# - document_summary in finding metadata
# - source_citation in finding metadata
# - detailed_risks with comprehensive remediation plans
```

## Benefits

1. **Better Context Awareness:** LLM has access to internal policies and external standards
2. **Reduced Hallucinations:** Findings must cite sources from provided context
3. **More Actionable:** Detailed remediation steps with code examples
4. **Business-Focused:** Clear explanation of business impact
5. **Comprehensive:** Document summary + detailed findings + detailed risks
6. **Traceable:** Source citations with exact quotes
7. **Prioritized:** Risk scoring helps focus on high-impact issues

## Future Enhancements

- [ ] Add support for custom prompt templates per organization
- [ ] Implement prompt versioning for A/B testing
- [ ] Add support for domain-specific security frameworks (FinTech, Healthcare, etc.)
- [ ] Integrate with threat intelligence feeds for real-time threat data
- [ ] Add support for multi-language security analysis
