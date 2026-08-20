# Verbose LLM Transaction Logging

This document explains the comprehensive verbose logging system implemented for debugging LLM transactions in the security analysis pipeline.

## 🎯 Overview

The verbose logging system provides detailed visibility into every LLM transaction, including timing, token usage, request/response content, and error handling. This is essential for debugging, performance optimization, and cost monitoring.

## 🔧 Environment Variables

### Basic Logging
```bash
export TRACE_LLM=true                    # Enable basic LLM transaction logging
export TRACE_SECURITY_REVIEW=true        # Enable security review specific logging
```

### Detailed Logging
```bash
export TRACE_LLM_CONTEXT=true            # Include request/response context (500-1000 chars)
export TRACE_LLM_FULL=true                # Include full request/response content (sensitive!)
```

### All Logging Enabled (Development Only)
```bash
export TRACE_LLM=true
export TRACE_LLM_CONTEXT=true
export TRACE_LLM_FULL=true
export TRACE_SECURITY_REVIEW=true
```

## 📊 What Gets Logged

### 🤖 Transaction Lifecycle
- **Start**: Transaction ID, operation type, provider, user ID, content metrics
- **Provider Validation**: Client configuration checks
- **Routing**: Which provider method is called
- **Completion**: Success/failure status, timing, results summary

### 📤 Request Details
- Model name and provider
- Input content length and preview
- Maximum tokens and response format
- Context chunks count and availability
- API type (chat.completions vs responses API)

### 📥 Response Details
- API call duration in milliseconds
- Response length and content preview
- Token usage (prompt, completion, total)
- Finish reason (stop, length, content_filter, etc.)
- Number of choices returned

### 🔍 Moderation Tracking
- Input moderation duration and changes
- Output moderation duration and changes
- Content filtering results
- Sanitization applied

### ⏱️ Performance Metrics
- Total transaction duration
- API call duration
- Moderation duration
- Parsing duration
- Component extraction timing

### ❌ Error Handling
- Error type and message
- Transaction duration at failure
- Available context (choices, usage, etc.)
- Partial response content for debugging

## 📝 Log Examples

### Successful Transaction
```
🤖 LLM Transaction Started {
  'transaction_id': 'a1b2c3d4',
  'operation': 'analyze_security',
  'provider': 'openai',
  'model': 'gpt-5',
  'user_id': 'default',
  'content_length': 5432,
  'components_count': 12,
  'context_chunks_count': 3
}

📤 LLM Request Details {
  'transaction_id': 'a1b2c3d4',
  'provider': 'openai',
  'model': 'gpt-5',
  'input_length': 8756,
  'max_tokens': 8000,
  'response_format': 'json_object'
}

📥 LLM Response Received {
  'transaction_id': 'a1b2c3d4',
  'model': 'gpt-5',
  'api_duration_ms': 3420,
  'response_length': 12456,
  'usage': {
    'prompt_tokens': 2156,
    'completion_tokens': 3421,
    'total_tokens': 5577
  }
}

✅ LLM Transaction Completed Successfully {
  'transaction_id': 'a1b2c3d4',
  'total_duration_ms': 3850,
  'findings_generated': 8,
  'threats_generated': 15,
  'result_summary': {
    'findings_by_priority': {'P0': 2, 'P1': 3, 'P2': 2, 'P3': 1}
  }
}
```

### Failed Transaction
```
❌ LLM Transaction Failed {
  'transaction_id': 'e5f6g7h8',
  'operation': 'extract_components',
  'provider': 'openai',
  'total_duration_ms': 1250,
  'error_type': 'JSONDecodeError',
  'error_message': 'Expecting value: line 1 column 1',
  'error_details': {
    'has_choices': True,
    'choices_count': 1,
    'has_usage': True
  }
}
```

## 🔍 Debugging Scenarios

### Performance Issues
- Monitor API call duration vs total duration
- Identify bottlenecks in moderation or parsing
- Track token usage for cost optimization

### Error Diagnosis
- See exact error messages and stack traces
- Identify if errors are configuration, API, or parsing related
- View partial responses for debugging

### Provider Comparison
- Compare timing across OpenAI, Anthropic, Gemini
- Track token efficiency per provider
- Monitor error rates by provider

### Content Issues
- View request content being sent to LLM
- Check if moderation is changing content unexpectedly
- Verify response parsing is working correctly

## 🚨 Security Considerations

### ⚠️ Sensitive Data Warning
- `TRACE_LLM_FULL=true` logs complete request/response content
- This includes document content, analysis results, and potentially sensitive information
- **Never enable in production environments**

### 🔒 Recommended Settings
- **Production**: `TRACE_LLM=true` (basic metrics only)
- **Development**: `TRACE_LLM=true, TRACE_LLM_CONTEXT=true`
- **Debugging**: All variables enabled temporarily

### 🛡️ Data Protection
- Logs are structured JSON for easy filtering
- Content previews are truncated in basic logging
- User IDs are logged for audit trails

## 🛠️ Usage

### Enable for Development
```bash
# Run the helper script
# From the repository root
python backend/scripts/enable_verbose_llm_logging.py

# Or set manually
export TRACE_LLM=true
export TRACE_LLM_CONTEXT=true
python -m uvicorn app.main:app --reload
```

### View Logs in Real-time
```bash
# Filter for LLM transactions
tail -f backend.log | grep "🤖\|📤\|📥\|✅\|❌"

# Filter for specific transaction
tail -f backend.log | grep "transaction_id.*a1b2c3d4"

# Filter for errors only
tail -f backend.log | grep "❌"
```

### Analyze Performance
```bash
# Extract timing data
grep "api_duration_ms" backend.log | jq '.api_duration_ms'

# Token usage analysis
grep "total_tokens" backend.log | jq '.total_tokens'

# Error rate by provider
grep "❌.*provider" backend.log | sort | uniq -c
```

## 📈 Monitoring Integration

### Metrics to Track
- Average API call duration by provider
- Token usage per analysis type
- Error rates by error type
- Moderation impact on content
- Transaction success rates

### Alerting Thresholds
- API call duration > 30 seconds
- Error rate > 5% in 10-minute window
- Token usage > 50,000 per hour
- Moderation changes > 50% of requests

## 🔄 Future Enhancements

### Planned Features
- Automatic log aggregation and analysis
- Performance dashboards
- Cost tracking and alerts
- Error pattern recognition
- Provider performance comparisons

### Integration Points
- APM tools (DataDog, New Relic)
- Log analysis platforms (ELK, Splunk)
- Monitoring systems (Prometheus, Grafana)
- Alerting systems (PagerDuty, Opsgenie)

---

**Note**: This logging system is designed for development and debugging. Always ensure sensitive data is properly protected in production environments.
