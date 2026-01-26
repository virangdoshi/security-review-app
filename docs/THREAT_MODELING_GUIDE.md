# Threat Modeling Guide

This guide explains the comprehensive threat modeling capabilities of the Security Design Review Assistant, supporting multiple industry-standard frameworks.

## 🎯 Overview

The system supports multiple threat modeling frameworks to provide comprehensive security analysis. Each framework offers different perspectives on security threats and can be configured based on your organization's needs.

## 🔧 Supported Frameworks

### 1. STRIDE
**Microsoft's threat modeling framework** - The most widely used framework for identifying security threats.

**Categories:**
- **Spoofing** - Identity impersonation attacks
- **Tampering** - Data modification attacks
- **Repudiation** - Denial of actions
- **Information Disclosure** - Data exposure
- **Denial of Service** - Service availability attacks
- **Elevation of Privilege** - Unauthorized access

**Use Case:** General-purpose threat modeling, quick assessments

### 2. PASTA
**Process for Attack Simulation and Threat Analysis** - Business-focused, risk-based approach.

**Stages:**
1. **Define Business Objectives** - Understand business goals
2. **Define Technical Scope** - Identify technical components
3. **Decompose Application** - Analyze system architecture
4. **Threat Analysis** - Identify potential threats
5. **Vulnerability Analysis** - Find weaknesses
6. **Attack Modeling** - Model attack scenarios
7. **Risk Management** - Assess and mitigate risks

**Use Case:** Business-critical applications, compliance requirements

### 3. DREAD
**Risk assessment model** - Quantitative approach to threat prioritization.

**Factors:**
- **Damage** - Potential damage (1-3)
- **Reproducibility** - Ease of reproduction (1-3)
- **Exploitability** - Ease of exploitation (1-3)
- **Affected Users** - Number of affected users (1-3)
- **Discoverability** - Ease of discovery (1-3)

**Risk Score:** Average of all factors (1-3 scale)

**Use Case:** Risk prioritization, resource allocation

### 4. TRIKE
**Asset-centric threat modeling** - Focus on assets and their protection.

**Elements:**
- **Assets** - System assets and their value
- **Threats** - Threats to assets
- **Requirements** - Security requirements
- **Risks** - Asset risks

**Use Case:** Asset-focused organizations, data protection

### 5. VAST
**Visual threat modeling** - Process-driven visual approach.

**Elements:**
- **Data Flow** - System data flows
- **Attack Trees** - Attack scenario trees
- **Threat Intelligence** - External threat data
- **Process Methodology** - Process-driven approach

**Use Case:** Visual documentation, process-heavy organizations

### 6. OCTAVE
**Organization-focused risk assessment** - Strategic, organizational approach.

**Phases:**
1. **Build Asset-Based Threat Profiles** - Identify critical assets
2. **Identify Infrastructure Vulnerabilities** - Find system weaknesses
3. **Develop Security Strategy** - Create security strategy

**Use Case:** Enterprise-wide security, strategic planning

## ⚙️ Configuration

### Default Configuration
```json
{
  "stride": {
    "enabled": true,
    "weight": 1.0,
    "categories": ["Spoofing", "Tampering", "Repudiation", "Information Disclosure", "Denial of Service", "Elevation of Privilege"]
  },
  "pasta": {
    "enabled": true,
    "weight": 0.9,
    "stages": ["Define Business Objectives", "Define Technical Scope", "Decompose Application", "Threat Analysis", "Vulnerability Analysis", "Attack Modeling", "Risk Management"]
  },
  "dread": {
    "enabled": true,
    "weight": 0.8,
    "factors": ["Damage", "Reproducibility", "Exploitability", "Affected Users", "Discoverability"]
  },
  "trike": {
    "enabled": false,
    "weight": 0.7
  },
  "vast": {
    "enabled": false,
    "weight": 0.6
  },
  "octave": {
    "enabled": false,
    "weight": 0.5
  }
}
```

### Update Configuration
```bash
curl -X POST "http://localhost:8000/api/user/threat-models/{model_name}/config" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "threat_model": "stride",
    "enabled": true,
    "config": {
      "categories": ["Spoofing", "Tampering", "Repudiation", "Information Disclosure", "Denial of Service", "Elevation of Privilege"]
    },
    "weight": 1.0
  }'
```

## 📊 Analysis Process

### 1. Component Extraction
The system first extracts system components from your document:
- Databases, APIs, queues, caches
- Load balancers, firewalls, auth systems
- External services, third-party integrations

### 2. Multi-Model Analysis
Each enabled framework analyzes the components:

#### STRIDE Analysis
```python
# Example STRIDE threat for API component
{
  "id": "stride_api_001",
  "category": "Spoofing",
  "title": "API Authentication Bypass",
  "description": "Attacker could spoof API requests if authentication is weak",
  "component": "User API",
  "likelihood": "Medium",
  "impact": "High",
  "mitigation": "Implement strong authentication with multi-factor support"
}
```

#### PASTA Analysis
```python
# Example PASTA threat with business impact
{
  "id": "pasta_db_001",
  "category": "Data Breach",
  "title": "Database Data Exfiltration",
  "description": "Customer data could be exfiltrated through SQL injection",
  "component": "Customer Database",
  "business_impact": "High - Regulatory fines and customer loss",
  "attack_stage": "Attack Modeling",
  "risk_score": 8.5
}
```

#### DREAD Analysis
```python
# Example DREAD threat with quantitative scoring
{
  "id": "dread_auth_001",
  "category": "Authentication",
  "title": "Credential Stuffing Attack",
  "description": "Automated credential testing against authentication system",
  "component": "Authentication Service",
  "dread_scores": {
    "damage": 3,
    "reproducibility": 3,
    "exploitability": 2,
    "affected_users": 3,
    "discoverability": 2
  },
  "dread_total": 2.6,
  "risk_level": "High"
}
```

### 3. Threat Consolidation
The system consolidates threats from all frameworks:
- **Deduplication** - Remove duplicate threats
- **Ranking** - Sort by risk score and weight
- **Consolidation** - Merge similar threats
- **Prioritization** - Prioritize by overall risk

### 4. Enhanced Analysis
Threats are enhanced with:
- **Knowledge Sources** - Relevant policies and standards
- **Custom Knowledge** - Organization-specific guidance
- **Vector Search** - Semantic similarity to known threats
- **Citations** - Evidence from multiple sources

## 🔍 Using Different Frameworks

### STRIDE for Quick Assessments
Best for:
- Rapid threat assessments
- Development teams
- Agile environments
- General security reviews

### PASTA for Business-Critical Applications
Best for:
- Business stakeholders
- Compliance requirements
- Risk management
- Executive reporting

### DREAD for Risk Prioritization
Best for:
- Resource allocation
- Risk management
- Security teams
- Budget planning

### TRIKE for Asset-Focused Organizations
Best for:
- Data protection
- Asset management
- Compliance teams
- Risk assessment

### VAST for Visual Documentation
Best for:
- Process documentation
- Visual teams
- Architecture reviews
- Process improvement

### OCTAVE for Enterprise Security
Best for:
- Strategic planning
- Enterprise-wide security
- Risk management
- Compliance teams

## 📈 Results and Reporting

### Threat Summary
```json
{
  "threats": [...],
  "model_results": {
    "stride": {
      "threats": 15,
      "categories": ["Spoofing", "Tampering", "Information Disclosure"],
      "weight": 1.0
    },
    "pasta": {
      "threats": 12,
      "categories": ["Data Breach", "Unauthorized Access"],
      "weight": 0.9
    },
    "dread": {
      "threats": 10,
      "categories": ["High Risk", "Medium Risk"],
      "weight": 0.8
    }
  },
  "summary": {
    "total_threats": 37,
    "models_used": ["stride", "pasta", "dread"],
    "high_risk_threats": 8,
    "categories": ["Spoofing", "Data Breach", "Authentication"]
  }
}
```

### Enhanced Findings
Each threat includes:
- **Framework Source** - Which framework identified it
- **Risk Score** - Overall risk assessment
- **Citations** - Relevant knowledge sources
- **Mitigation** - Recommended actions
- **Business Impact** - Business context (PASTA)

## 🎛 Best Practices

### Framework Selection
- **Start with STRIDE** - Most widely understood
- **Add PASTA** for business context
- **Use DREAD** for quantitative analysis
- **Consider TRIKE** for asset focus
- **Use VAST** for visual documentation
- **Add OCTAVE** for enterprise context

### Configuration Tips
- **Weight Models** - Adjust weights based on importance
- **Enable Selectively** - Don't enable all models initially
- **Customize Categories** - Tailor to your organization
- **Monitor Performance** - Track analysis time and quality

### Analysis Quality
- **Provide Context** - More context = better analysis
- **Use Clear Language** - Avoid ambiguity
- **Include Components** - Detailed component descriptions
- **Business Context** - Include business objectives

## 🔧 Advanced Features

### Custom Frameworks
Add your own threat modeling framework:

```python
# In threat_modeling_service.py
class CustomFramework(Enum):
    CUSTOM_FRAMEWORK = "custom_framework"
    
    def get_config(self):
        return {
            "categories": ["Custom Category 1", "Custom Category 2"],
            "focus_areas": ["Custom Focus 1", "Custom Focus 2"]
        }
```

### Integration with Knowledge Sources
Threats are enhanced with:
- **OWASP Top 10** - Web application threats
- **ASVS** - Security verification requirements
- **NIST CSF** - Framework controls
- **ISO 27001** - Compliance requirements

### Custom Risk Scoring
Implement custom risk scoring algorithms:

```python
def custom_risk_score(threat, component, context):
    # Custom risk calculation
    severity = threat.severity_score
    likelihood = threat.likelihood_score
    business_impact = context.business_impact_score
    
    return (severity * likelihood * business_impact) / 3
```

## 📊 Analytics and Metrics

### Threat Analytics
```bash
curl -X GET "http://localhost:8000/api/analysis/threat-analytics" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Framework Performance
Track which frameworks provide the most value:
- **Threat Count** - Number of threats identified
- **Unique Threats** - Framework-specific threats
- **Risk Distribution** - Risk score distribution
- **Coverage Analysis** - Component coverage

## 🚨 Troubleshooting

### Common Issues

**Too Many Threats**
- Adjust model weights
- Refine component descriptions
- Focus on critical components
- Use selective framework enablement

**Duplicate Threats**
- Check consolidation logic
- Review framework configurations
- Adjust deduplication thresholds
- Review component naming

**Low-Quality Threats**
- Improve component descriptions
- Add business context
- Use more specific terminology
- Review framework prompts

### Debug Mode
Enable detailed threat modeling logs:

```bash
# In .env.local
DEBUG=true
LOG_LEVEL=debug
THREAT_MODELING_DEBUG=true
```

## 📚 Additional Resources

- [STRIDE Threat Modeling](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling) - Microsoft STRIDE guide
- [PASTA Methodology](https://www.owasp.org/index.php/PASTA) - OWASP PASTA documentation
- [DREAD Model](https://owasp.org/www-project-threat-risk-modeling/) - OWASP DREAD documentation
- [TRIKE Threat Modeling](https://trike.sourceforge.net/) - TRIKE framework documentation
- [VAST Methodology](https://www.youtube.com/watch?v=TaB2QqChHmU) - VAST threat modeling
- [OCTAVE Methodology](https://www.cert.org/octave/) - CERT OCTAVE framework
