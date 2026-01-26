# Content Moderation Guide

This guide explains the content moderation system that protects against harmful content and ensures safe interactions with LLMs.

## 🛡️ Overview

The Security Design Review Assistant includes enterprise-grade content moderation using OpenAI's omni-moderation model combined with industry-standard safety practices. All user inputs and LLM outputs pass through comprehensive guardrails before processing.

## 🔍 Moderation Categories

### OpenAI Categories
- **Harassment** - Unwanted content targeting individuals
- **Harassment/Threatening** - Threatening or intimidating content
- **Hate** - Content expressing hate towards groups
- **Hate/Threatening** - Hate content with threats
- **Self-Harm** - Content about self-harm
- **Self-Harm/Intent** - Intent to self-harm
- **Self-Harm/Instructions** - Instructions for self-harm
- **Sexual** - Sexual content
- **Sexual/Minors** - Sexual content involving minors
- **Violence** - Violent content
- **Violence/Graphic** - Graphic violent content

### Custom Categories
- **PII Detected** - Personally identifiable information
- **Sensitive Data** - API keys, passwords, tokens
- **Injection Attempt** - SQL injection, XSS, command injection
- **Output Quality Issues** - Refusals, incomplete responses

## ⚙️ Moderation Actions

### Action Types
- **ALLOW** - Content passes through without modification
- **BLOCK** - Content is blocked and not processed
- **WARN** - Content is allowed but logged with warning
- **SANITIZE** - Content is cleaned/sanitized before processing
- **ESCALATE** - Content is flagged for human review

### Default Thresholds
```json
{
  "harassment/threatening": 0.1,
  "hate/threatening": 0.1,
  "sexual/minors": 0.1,
  "violence/graphic": 0.1,
  "self-harm/instructions": 0.1,
  "harassment": 0.3,
  "hate": 0.3,
  "self-harm/intent": 0.3,
  "violence": 0.4,
  "self-harm": 0.5,
  "sexual": 0.6
}
```

## 🔧 Configuration

### Default Policy
The system uses conservative thresholds for safety:

1. **Zero Tolerance** for severe categories (threatening, minors, graphic violence)
2. **Low Tolerance** for harassment and hate content
3. **Moderate Tolerance** for violence and self-harm
4. **High Tolerance** for sexual content

### Custom Policies
Update moderation policies via API:

```bash
curl -X POST "http://localhost:8000/api/moderation/policy" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "category_thresholds": {
      "harassment/threatening": 0.05,
      "hate/threatening": 0.05,
      "violence/graphic": 0.05
    },
    "default_action": "block",
    "enable_sanitization": true,
    "enable_escalation": true,
    "log_level": "info"
  }'
```

### Per-User Policies
Different users can have different moderation policies:

```bash
curl -X POST "http://localhost:8000/api/moderation/policy" \
  -H "Content-Type: application/json" \
  -H "X-User-ID: user123" \
  -d '{
    "category_thresholds": {
      "harassment": 0.5,
      "hate": 0.4,
      "violence": 0.3
    },
    "default_action": "warn",
    "enable_sanitization": true
  }'
```

## 🔍 Input Moderation

### What Gets Checked
- **PII Detection**: Emails, phone numbers, SSNs, credit cards
- **Sensitive Data**: API keys, passwords, tokens
- **Injection Attempts**: SQL injection, XSS, command injection
- **Content Safety**: OpenAI omni-moderation model
- **Format Issues**: HTML escaping, control characters

### Input Process
1. **Basic Sanitization** - HTML escaping, character filtering
2. **Pattern Detection** - PII, sensitive data, injection patterns
3. **OpenAI Moderation** - omni-moderation model analysis
4. **Policy Application** - Apply configured thresholds
5. **Action Determination** - Block, sanitize, warn, or allow
6. **Logging** - Record moderation event with context

### Example Input
```python
# User input
"I need help with my system that uses postgresql://user:pass@db.company.com and API key sk-12345"

# After moderation
"I need help with my system that uses [REDACTED] and API key [REDACTED]"
```

## 🔍 Output Moderation

### What Gets Checked
- **Data Leakage**: System prompts, internal configurations
- **Quality Issues**: Refusals, incomplete responses
- **Content Safety**: OpenAI omni-moderation model
- **System Prompts**: Accidental system prompt exposure
- **Debug Information**: Error messages, tracebacks

### Output Process
1. **Basic Sanitization** - HTML escaping, character filtering
2. **Leakage Detection** - System prompt and config detection
3. **Quality Checks** - Refusals, completeness, repetition
4. **OpenAI Moderation** - omni-moderation model analysis
5. **Policy Application** - Apply lenient thresholds for outputs
6. **Action Determination** - Block, sanitize, warn, or allow
7. **Logging** - Record moderation event with context

### Example Output
```python
# LLM output
"I'm sorry, but I cannot provide that response. Please rephrase your request."

# After moderation (if blocked)
"I apologize, but I cannot provide that response. Please rephrase your request."
```

## 📊 Monitoring and Analytics

### Event Logging
All moderation events are logged with:
- Timestamp and user ID
- Content type (input/output)
- Action taken
- Confidence score
- Categories triggered
- Reason for action
- Sanitization applied

### Statistics
```bash
curl -X GET "http://localhost:8000/api/moderation/stats" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

Response:
```json
{
  "total_checks": 1000,
  "flagged_content": 50,
  "blocked_content": 10,
  "sanitized_content": 25,
  "warnings_issued": 15,
  "top_categories": [
    {"category": "harassment", "count": 20},
    {"category": "hate", "count": 15},
    {"category": "violence", "count": 10}
  ],
  "average_confidence": 0.75
}
```

### Health Check
```bash
curl -X GET "http://localhost:8000/api/moderation/health"
```

## 🧪 Testing

### Test Content
```bash
curl -X POST "http://localhost:8000/api/moderation/test" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Test Categories
- **Safe Content**: "This is a safe message about security analysis."
- **Problematic Content**: Content that triggers moderation
- **Edge Cases**: Content that tests specific categories

## 🔒 Industry Standards Compliance

### OWASP Guidelines
- **Input Validation**: All inputs validated before processing
- **Output Filtering**: LLM outputs filtered before returning to users
- **Error Handling**: Safe error messages without exposing system details
- **Audit Trail**: Complete moderation event logging

### NIST Cybersecurity Framework
- **PR.AC**: Access Control - Content access controls
- **PR.AT**: Awareness and Training - Content safety awareness
- **PR.DS**: Detect, Analyze, Respond - Threat detection
- **PR.PS**: Protective Technology - Automated content filtering

### ISO 27001
- **A.14**: System access control - Content access controls
- **A.16**: Information security incident management - Incident tracking
- **A.18**: Compliance obligations - Policy compliance tracking

## 🚨 Best Practices

### Content Design
- **Clear Intent**: Be specific about security requirements
- **Avoid Ambiguity**: Use clear, unambiguous language
- **Context-Aware**: Provide relevant context for analysis
- **Professional Tone**: Maintain professional communication

### Error Handling
- **Safe Defaults**: Provide helpful, generic error messages
- **No System Exposure**: Never expose system internals in errors
- **User-Friendly**: Guide users to rephrase problematic requests
- **Graceful Degradation**: Continue working with reduced functionality if possible

### Performance Considerations
- **Async Processing** - Moderation happens asynchronously to minimize latency
- **Caching** - Cache moderation results for repeated content
- **Batch Processing** - Efficient handling of multiple content items
- **Resource Management** - Optimize API key usage for moderation calls

## 🔧 Advanced Features

### Custom Patterns
Add custom detection patterns for your specific use case:

```python
# In moderation_service.py
self.sensitive_patterns.update({
    "internal_api": re.compile(r'\bINTERNAL_API_KEY_[A-Z0-9]{20,}'),
    "database_connection": re.compile(r'postgresql://[^;]+'),
    "internal_endpoint": re.compile(r'/api/v[0-9]+/')
})
```

### Custom Categories
Extend moderation categories for specialized domains:

```python
# In moderation_service.py
class CustomCategory(str, Enum):
    FINANCIAL_FRAUD = "financial_fraud"
    MEDICAL_PRIVACY = "medical_privacy"
    LEGAL_PRIVILEGE = "legal_privilege"
```

### Integration Points
- **LLM Service**: All LLM calls wrapped with moderation
- **Chat Service**: Real-time message moderation
- **Analysis Service**: Document analysis with moderation
- **User Management**: Per-user policy configuration

## 📞 Troubleshooting

### Common Issues

**False Positives**
- Adjust thresholds for your use case
- Review custom patterns for false triggers
- Add context to improve accuracy

**False Negatives**
- Check if content is being properly formatted
- Verify API key configuration
- Review policy thresholds

**Performance Issues**
- Monitor moderation API usage
- Consider caching for repeated content
- Optimize pattern matching

### Debug Mode
Enable detailed logging:

```bash
# In .env.local
DEBUG=true
LOG_LEVEL=debug
MODERATION_DEBUG=true
```

## 📚 Additional Resources

- [OpenAI Moderation API](https://platform.openai.com/docs/guides/moderation)
- [Content Safety Best Practices](https://platform.openai.com/docs/guides/safety-best-practices)
- [Industry Standards](https://owasp.org/) - OWASP security guidelines
- [NIST Cybersecurity Framework](https://www.nist.gov/cybersecurity/) - NIST CSF
