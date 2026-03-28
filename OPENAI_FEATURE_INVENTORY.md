# OpenAI Feature Inventory - Complete Analysis

## Executive Summary
This document catalogs ALL OpenAI features currently used in the codebase to ensure 100% feature parity with Gemini implementation.

## 1. API Client Configuration

### Client Types Used
- **AsyncOpenAI**: Primary client for async operations
- **OpenAI (Sync)**: Used in gpt-5-mini Responses API

### Client Initialization Parameters
```python
AsyncOpenAI(api_key=openai_key)
OpenAI(api_key=openai_key)  # For Responses API
```

## 2. Chat Completions API Features

### 2.1 Message Format
**Roles Used:**
- `system`: System prompts for context/instructions
- `user`: User input/queries
- `assistant`: (Not explicitly used in current implementation)

**Message Structure:**
```python
messages=[
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."}
]
```

### 2.2 Models Used
- **gpt-4o-mini**: Component extraction, gap analysis, chat queries, document summarization
- **gpt-5.1**: Security analysis, threat modeling, OWASP analysis, MITRE analysis, comprehensive analysis
- **gpt-5-mini**: Alternative implementation using Responses API

### 2.3 Parameters Used

#### Standard Parameters
- `model`: Model identifier (required)
- `messages`: Array of message objects (required)
- `temperature`: NOT explicitly set (uses default)
- `max_completion_tokens`: Used in several calls (2000, 6000, 8000)
- `response_format`: `{"type": "json_object"}` - **CRITICAL FEATURE**

#### Response Format Usage
**JSON Mode is EXTENSIVELY used:**
- Component extraction
- Threat analysis
- Security analysis
- Gap analysis
- All analyzer services (OWASP, MITRE, compliance, etc.)

### 2.4 Response Structure Accessed

**Primary Response Fields:**
```python
response.choices[0].message.content  # Main content
response.choices[0].finish_reason    # Completion reason
response.usage                        # Token usage (optional)
```

**Token Usage Fields (when available):**
```python
response.usage.prompt_tokens
response.usage.completion_tokens
response.usage.total_tokens
```

## 3. Features NOT Currently Used

### ❌ Streaming
- No streaming implementation found
- All calls use standard completion

### ❌ Function/Tool Calling
- No function calling found
- No tool definitions
- No function_call or tools parameters

### ❌ Vision/Image Inputs
- No image_url in messages
- No vision model usage
- Text-only implementation

### ❌ Advanced Parameters
- No `top_p`
- No `frequency_penalty`
- No `presence_penalty`
- No `logit_bias`
- No `n` (multiple completions)
- No `stop` sequences
- No `seed` for deterministic outputs

### ❌ Other Features
- No embeddings API usage
- No fine-tuning
- No assistants API
- No file uploads
- No DALL-E image generation

## 4. Error Handling Patterns

### Current Error Handling
```python
try:
    response = await self.openai_client.chat.completions.create(...)
    # Process response
except Exception as e:
    logger.error(f"Failed: {e}")
    return []  # or default value
```

**Error Types to Handle:**
- General exceptions (catch-all)
- No specific OpenAI error type handling
- No rate limit handling
- No content filter handling

## 5. Response Processing Patterns

### 5.1 JSON Parsing
**Standard Pattern:**
```python
raw_result = response.choices[0].message.content
result = json.loads(raw_result)
# Extract specific fields from result
```

### 5.2 Fallback Regex Extraction
**Used in security analysis:**
```python
# If JSON parsing fails, use regex to extract JSON
json_match = re.search(r'\{[\s\S]*\}', raw_result)
if json_match:
    result = json.loads(json_match.group(0))
```

### 5.3 Output Moderation
**Applied to both input and output:**
```python
moderated_content = await self._apply_input_moderation_if_enabled(...)
moderated_result = await self._apply_output_moderation_if_enabled(...)
```

## 6. Raw Output Capture

**Comprehensive logging system:**
```python
raw_output_capture = capture_raw_output(
    transaction_id=transaction_id,
    operation='operation_name',
    provider='openai',
    model='model_name',
    raw_response=raw_result,
    usage=usage,
    api_duration_ms=api_call_duration,
    finish_reason=finish_reason
)
```

## 7. Usage Locations

### 7.1 LLMService (Primary)
- `extract_components()`: gpt-4o-mini, JSON mode, 2000 tokens
- `analyze_threats()`: gpt-5.1, JSON mode, 6000 tokens
- `analyze_security()`: gpt-5.1, JSON mode, 8000 tokens
- `analyze_gaps()`: gpt-4o-mini, JSON mode, 2000 tokens
- `query_with_context()`: gpt-4o-mini, no JSON mode
- `summarize_document()`: gpt-4o-mini, JSON mode
- `one_shot_comprehensive_analysis()`: gpt-5.1, JSON mode

### 7.2 Analyzer Services (Direct OpenAI Client Access)
**These bypass LLMService and call openai_client directly:**
- `OptimizedSecurityAnalyzer`: 2 calls, gpt-5.1, JSON mode
- `HybridSecurityAnalyzer`: 2 calls, gpt-5.1, JSON mode
- `ComprehensiveSecurityAnalyzer`: 3 calls, gpt-5.1, JSON mode
- `OWASP2025Analyzer`: 2 calls, gpt-5.1, JSON mode
- `OWASPAnalyzer`: 1 call, gpt-5.1, JSON mode
- `MITREAnalyzer`: 2 calls, gpt-5.1, JSON mode
- `ComplianceAnalyzer`: 2 calls, gpt-5.1, JSON mode
- `ThreatModelingService`: 2 calls (PASTA, DREAD), gpt-5.1, JSON mode

### 7.3 GPT-5-mini Responses API
**Separate implementation:**
```python
response = self.openai_responses_client.responses.create(
    model="gpt-5-mini",
    input=[...],
    reasoning={"effort": "medium"}
)
```

## 8. Critical Requirements for Gemini Parity

### 8.1 MUST HAVE Features
1. ✅ **JSON Mode**: Absolutely critical - used in 90% of calls
2. ✅ **System Prompts**: All calls use system role
3. ✅ **Max Tokens Control**: Various limits (2000, 6000, 8000)
4. ✅ **Async Support**: All operations are async
5. ✅ **Response Structure**: Must match OpenAI's response.choices[0].message.content
6. ✅ **Error Handling**: Must handle failures gracefully

### 8.2 Input Normalization Required
- Message format: `[{"role": "system/user", "content": "..."}]`
- Parameters: `model`, `messages`, `max_completion_tokens`, `response_format`
- Map `max_completion_tokens` to Gemini's `max_output_tokens`
- Map `response_format={"type": "json_object"}` to Gemini's JSON mode

### 8.3 Output Normalization Required
- Response structure must match:
  ```python
  response.choices[0].message.content
  response.choices[0].finish_reason
  response.usage (optional)
  ```
- Must return valid JSON when `response_format` is set
- Must handle empty/null responses

### 8.4 Error Mapping Required
- Map Gemini errors to generic exceptions
- Handle content filtering/safety blocks
- Handle rate limits
- Handle API errors

## 9. Testing Requirements

### 9.1 Test Cases Needed
1. Component extraction with JSON mode
2. Threat analysis with JSON mode
3. Security analysis with JSON mode
4. Gap analysis with JSON mode
5. Query without JSON mode
6. Various token limits (2000, 6000, 8000)
7. System + user message format
8. Error handling (invalid JSON, API errors)
9. Response structure compatibility
10. All analyzer services

### 9.2 Validation Criteria
- ✅ Same input produces same output structure
- ✅ JSON parsing works identically
- ✅ Token limits are respected
- ✅ Error handling is equivalent
- ✅ Response fields are accessible
- ✅ No code changes needed in calling code

## 10. Implementation Priority

### Phase 1: Core LLMService Methods (CRITICAL)
1. `_analyze_security_with_gemini()` - Already exists, needs parity check
2. `_extract_components_with_gemini()` - Already exists, needs parity check
3. `_analyze_threats_with_gemini()` - Already exists, needs parity check
4. `_analyze_gaps_with_gemini()` - Needs implementation

### Phase 2: Analyzer Services (HIGH)
All analyzer services currently bypass LLMService and call OpenAI directly.
**Options:**
A. Update analyzers to use LLMService methods (RECOMMENDED)
B. Add Gemini support to each analyzer (NOT RECOMMENDED - violates DRY)

### Phase 3: Response API Parity (MEDIUM)
- GPT-5-mini Responses API equivalent for Gemini

## 11. Current Gemini Implementation Status

### Existing Gemini Methods
1. ✅ `_extract_components_with_gemini()` - EXISTS
2. ✅ `_analyze_threats_with_gemini()` - EXISTS  
3. ✅ `_analyze_security_with_gemini()` - EXISTS
4. ❌ `_analyze_gaps_with_gemini()` - MISSING

### Known Issues
1. ⚠️ Gemini methods return tuples, OpenAI methods return tuples (FIXED)
2. ⚠️ Gemini client initialization uses direct API key (FIXED)
3. ⚠️ Database key retrieval works (FIXED)
4. ❌ Document content not found issue (SEPARATE ISSUE - not LLM related)

## 12. Conclusion

**Feature Parity Assessment:**
- **Simple**: No streaming, no function calling, no vision
- **Critical**: JSON mode, system prompts, token limits, async
- **Status**: ~70% complete - core methods exist but need verification
- **Blockers**: Analyzer services bypass LLMService, need refactoring

**Recommendation:**
1. Verify existing Gemini methods match OpenAI behavior exactly
2. Implement missing `_analyze_gaps_with_gemini()`
3. Refactor analyzer services to use LLMService instead of direct OpenAI calls
4. Create comprehensive integration tests
