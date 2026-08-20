# Raw LLM Output Capture System

This document explains the comprehensive system implemented to always capture and store raw LLM output for debugging, transparency, and analysis purposes.

## 🎯 Overview

The raw output capture system ensures that every LLM transaction's complete response is captured, logged, and stored for:
- **Debugging**: Complete visibility into LLM responses for troubleshooting
- **Transparency**: Full audit trail of all AI-generated content
- **Analysis**: Performance monitoring and cost tracking
- **Compliance**: Record retention for regulatory requirements
- **Quality Assurance**: Review and improvement of AI responses

## 🔧 Implementation Components

### 1. Capture Function (`capture_raw_output`)

**Location**: `backend/app/services/llm_service.py`

**Purpose**: Centralized function for capturing raw LLM output with comprehensive metadata

**Features**:
- Transaction ID tracking
- Provider and model identification
- Token usage capture
- API timing measurement
- Finish reason logging
- Structured metadata storage

```python
def capture_raw_output(
    transaction_id: str,
    operation: str,
    provider: str,
    model: str,
    raw_response: str,
    usage: Any = None,
    api_duration_ms: int = None,
    finish_reason: str = None,
    additional_metadata: Dict[str, Any] = None
) -> Dict[str, Any]
```

### 2. Enhanced LLM Methods

**Updated Methods**:
- `extract_components()` - Returns components + raw output
- `analyze_threats()` - Returns threats + raw output
- `analyze_security()` - Enhanced with raw output capture
- `_extract_components_with_gpt5_mini()` - GPT-5-mini specific capture

**Key Changes**:
- All methods now return raw output alongside processed results
- Comprehensive logging with transaction tracking
- Error handling with raw output preservation

### 3. Storage Manager (`RawOutputManager`)

**Location**: `backend/scripts/raw_output_manager.py`

**Purpose**: File system storage and management of raw outputs

**Features**:
- JSON file storage with structured metadata
- Transaction ID-based retrieval
- Usage analysis and reporting
- Automatic cleanup of old outputs
- Provider/operation filtering

## 📊 What Gets Captured

### Transaction Metadata
```json
{
  "transaction_id": "a1b2c3d4",
  "timestamp": "2024-01-26T01:52:00.000Z",
  "operation": "extract_components",
  "provider": "openai",
  "model": "gpt-4o-mini",
  "response_length": 1256,
  "api_duration_ms": 3420,
  "finish_reason": "stop"
}
```

### Token Usage
```json
{
  "usage": {
    "prompt_tokens": 2156,
    "completion_tokens": 3421,
    "total_tokens": 5577
  }
}
```

### Complete Raw Response
```json
{
  "raw_response": "{\n  \"components\": [\n    {\n      \"name\": \"User Service\",\n      \"type\": \"api\"\n    }\n  ]\n}"
}
```

## 🔍 Logging Integration

### Transaction Lifecycle Logging
```
🤖 LLM Transaction Started {transaction_id, operation, provider}
📝 Raw Output Captured {transaction_id, operation, raw_length}
📥 LLM Response Received {transaction_id, duration, usage}
✅ LLM Transaction Completed Successfully {transaction_id, results}
```

### Environment Variables
```bash
export TRACE_LLM=true                    # Basic transaction logging
export TRACE_LLM_CONTEXT=true            # Request/response context
export TRACE_LLM_FULL=true                # Full content logging
```

## 📁 Storage Structure

### File Naming Convention
```
{operation}_{provider}_{model}_{transaction_id}_{timestamp}.json
```

**Example**:
```
extract_components_openai_gpt-4o-mini_a1b2c3d4_2024-01-26T01-52-00.json
```

### Directory Structure
```
raw_llm_outputs/
├── extract_components_openai_gpt-4o-mini_*.json
├── analyze_security_openai_gpt-5_*.json
├── analyze_threats_openai_gpt-4o-mini_*.json
└── extract_components_gpt-5-mini_gpt-5-mini_*.json
```

## 🛠️ Usage Examples

### Basic Capture
```python
# In LLM service method
raw_output_capture = capture_raw_output(
    transaction_id=transaction_id,
    operation='extract_components',
    provider='openai',
    model='gpt-4o-mini',
    raw_response=raw_result,
    usage=usage,
    api_duration_ms=api_call_duration
)

# Return with results
return components, raw_result
```

### Storage and Retrieval
```python
from backend.scripts.raw_output_manager import RawOutputManager
# Or from the scripts directory:
# cd backend/scripts && python -c "from raw_output_manager import RawOutputManager"

manager = RawOutputManager()

# Store raw output
filepath = manager.store_raw_output(
    transaction_id="a1b2c3d4",
    operation="extract_components",
    provider="openai",
    model="gpt-4o-mini",
    raw_response=raw_response,
    usage=usage_data
)

# Retrieve by transaction ID
output = manager.get_raw_output("a1b2c3d4")

# List all outputs
outputs = manager.list_raw_outputs(operation="extract_components")

# Analyze usage
usage_stats = manager.analyze_usage()
```

## 📈 Analysis and Reporting

### Usage Analysis
```python
usage_analysis = manager.analyze_usage()
print(f"Total tokens: {usage_analysis['total_tokens']}")
print(f"Provider breakdown: {usage_analysis['provider_stats']}")
print(f"Operation breakdown: {usage_analysis['operation_stats']}")
```

### Cost Tracking
```python
# Calculate costs based on token usage
def calculate_costs(usage_analysis, pricing):
    costs = {}
    for provider, stats in usage_analysis['provider_stats'].items():
        costs[provider] = {
            'input_cost': stats['prompt_tokens'] * pricing[provider]['input'],
            'output_cost': stats['completion_tokens'] * pricing[provider]['output'],
            'total_cost': stats['tokens'] * pricing[provider]['average']
        }
    return costs
```

### Performance Monitoring
```python
# Analyze API call durations
def analyze_performance(outputs):
    durations = [o['api_duration_ms'] for o in outputs if o.get('api_duration_ms')]
    return {
        'avg_duration': sum(durations) / len(durations),
        'min_duration': min(durations),
        'max_duration': max(durations),
        'total_calls': len(durations)
    }
```

## 🔍 Debugging Capabilities

### Transaction Reconstruction
```python
# Reconstruct complete transaction
def reconstruct_transaction(transaction_id):
    output = manager.get_raw_output(transaction_id)
    if output:
        print(f"Operation: {output['operation']}")
        print(f"Provider: {output['provider']}")
        print(f"Model: {output['model']}")
        print(f"Duration: {output['api_duration_ms']}ms")
        print(f"Tokens: {output['usage']}")
        print(f"Raw Response:\n{output['raw_response']}")
```

### Error Analysis
```python
# Find failed transactions
def find_errors():
    outputs = manager.list_raw_outputs()
    errors = [o for o in outputs if o.get('finish_reason') == 'error']
    return errors
```

### Quality Assessment
```python
# Analyze response quality
def assess_quality(outputs):
    quality_metrics = {}
    for output in outputs:
        raw = output['raw_response']
        quality_metrics[output['transaction_id']] = {
            'response_length': len(raw),
            'json_valid': is_valid_json(raw),
            'has_components': 'components' in raw,
            'completeness': calculate_completeness(raw)
        }
    return quality_metrics
```

## 🚨 Security Considerations

### Data Protection
- Raw outputs may contain sensitive information
- Files stored with appropriate permissions
- Automatic cleanup of old outputs
- Access logging and audit trails

### Privacy Controls
```bash
# Disable full content logging in production
unset TRACE_LLM_FULL

# Enable basic logging only
export TRACE_LLM=true
export TRACE_LLM_CONTEXT=false
```

### Retention Policy
```python
# Automatic cleanup
manager.cleanup_old_outputs(days=30)

# Compliance retention
manager.cleanup_old_outputs(days=365)  # For regulatory requirements
```

## 🔄 Integration Points

### Database Storage
```python
# Store in database alongside analysis
analysis = AnalysisResponse(
    # ... other fields
    raw_llm_output=raw_result,
    raw_output_metadata=raw_output_capture
)
```

### Monitoring Systems
```python
# Send to monitoring systems
def send_to_monitoring(raw_capture):
    metrics = {
        'llm_tokens_used': raw_capture['usage']['total_tokens'],
        'llm_duration_ms': raw_capture['api_duration_ms'],
        'llm_provider': raw_capture['provider'],
        'llm_model': raw_capture['model']
    }
    monitoring_client.send_metrics(metrics)
```

### Alerting
```python
# Alert on unusual patterns
def check_anomalies(usage_analysis):
    if usage_analysis['total_tokens'] > 100000:  # High usage
        send_alert("High token usage detected")
    
    for provider, stats in usage_analysis['provider_stats'].items():
        if stats['tokens'] > 50000:  # Provider-specific threshold
            send_alert(f"High {provider} usage: {stats['tokens']} tokens")
```

## 🎯 Benefits

### For Developers
- Complete debugging information
- Performance optimization insights
- Cost tracking and budgeting
- Quality assurance capabilities

### For Operations
- Usage monitoring and alerting
- Cost management and optimization
- Performance trend analysis
- Capacity planning

### For Compliance
- Complete audit trail
- Data retention policies
- Privacy controls
- Regulatory reporting

### For Quality Assurance
- Response quality assessment
- Model performance comparison
- Error pattern analysis
- Improvement tracking

---

## 📝 Summary

The raw LLM output capture system provides comprehensive visibility into all AI transactions while maintaining security and performance. It ensures that every LLM interaction is fully documented, analyzed, and available for debugging, compliance, and optimization purposes.

**Key Features**:
- ✅ Automatic capture for all LLM transactions
- ✅ Comprehensive metadata and timing information
- ✅ Structured storage and retrieval system
- ✅ Usage analysis and cost tracking
- ✅ Security and privacy controls
- ✅ Integration with monitoring and alerting
- ✅ Debugging and quality assurance tools

This system ensures complete transparency and traceability for all AI-powered security analysis operations.
