# One-Shot LLM Optimization Guide

## Overview

The security analysis system now uses **one-shot LLM optimization** as the default mode of operation, providing significant performance improvements while maintaining comprehensive analysis capabilities.

## Architecture

### Before Optimization
```
Document → Multiple LLM Calls (4+) → Analysis Results
├── Component Extraction Call
├── Threat Modeling Call  
├── Security Findings Call
└── Document Summary Call
```

### After One-Shot Optimization
```
Document → Single LLM Call → Comprehensive Analysis Results
├── Components, Threats, Findings, Summary
└── All extracted in one response
```

## Performance Benefits

- **75%+ reduction** in LLM API calls (1 vs 4+ calls)
- **Faster analysis times** with single comprehensive request
- **Token efficiency** through optimized prompts
- **Consistent user experience** across all endpoints
- **Cost reduction** with fewer API calls

## Implementation Details

### Core Components

#### 1. OptimizedLLMService
- **Location**: `backend/app/services/optimized_llm_service.py`
- **Purpose**: Performs comprehensive analysis in single LLM call
- **Model**: GPT-4o (forced for reliability)
- **Response**: Structured JSON with all analysis components

#### 2. OptimizedAnalysisService  
- **Location**: `backend/app/services/optimized_analysis_service.py`
- **Purpose**: Main analysis service using one-shot optimization
- **Features**: All CRUD operations, image analysis, PII redaction
- **Methods**: `perform_analysis()`, `get_analysis()`, `list_analyses()`, `delete_analysis()`

#### 3. Updated Routers
- **Analysis Router**: All endpoints use `OptimizedAnalysisService`
- **Integration Routers**: Confluence, Export, Jira updated
- **Background Tasks**: Always use optimized service

### Key Features

#### One-Shot Prompt Engineering
```python
system_prompt = """
You are a Principal Application Security Engineer performing comprehensive security analysis. 

TASK: Perform complete security analysis in ONE response covering:
1. Component extraction
2. STRIDE threat modeling  
3. Security findings generation
4. Document summary

OUTPUT FORMAT: Valid JSON with components, threats, findings, document_summary
"""
```

#### Context Optimization
- **Content limit**: 4000 characters for main document
- **Context chunks**: Top 8 most relevant security standards
- **Token efficiency**: Minimal but comprehensive context

#### Error Handling
- **Graceful fallbacks**: User-friendly error messages
- **Empty response handling**: Detect and report LLM issues
- **JSON validation**: Ensure proper response format

## API Changes

### Endpoints (No Breaking Changes)

All existing endpoints work identically but now use one-shot optimization:

- `POST /analyze` - Main analysis endpoint
- `GET /analyze/{id}` - Get analysis results
- `GET /analyze/{id}/status` - Get analysis status
- `GET /analyses` - List analyses
- `DELETE /analyses/{id}` - Delete analysis
- `POST /save-to-confluence` - Confluence integration
- `POST /export` - PDF/DOCX export
- `POST /create-jira-tickets` - Jira integration

### Response Format

Analysis responses now include optimization metadata:

```json
{
  "analysis_metadata": {
    "analysis_version": "3.0.0-optimized",
    "optimization": "one_shot_llm",
    "llm_calls_required": 1,
    "llm_calls_saved": 3,
    "frameworks_used": ["STRIDE", "OWASP Top 10", "MITRE ATT&CK"]
  }
}
```

## Configuration

### Environment Variables
- `OPENAI_API_KEY`: Required when `DEFAULT_LLM_PROVIDER=openai`
- `GEMINI_API_KEY`: Required when `DEFAULT_LLM_PROVIDER=gemini`
- `ANTHROPIC_API_KEY`: Reserved; Anthropic analysis is not implemented (no silent OpenAI fallback)
- `OPENAI_SECURITY_FALLBACK_MODEL`: Same-provider OpenAI model retry only (default `gpt-4o`)

There is **no** cross-provider fallback (OpenAI will not switch to Gemini, or vice versa).

### Service Initialization
```python
# Automatic - no configuration needed
service = OptimizedAnalysisService(db, user_id=user_id)
result = await service.perform_analysis(analysis_id, document_id, "security")
```

## Testing

### Unit Tests
```python
import pytest
from app.services.optimized_analysis_service import OptimizedAnalysisService

async def test_one_shot_analysis():
    service = OptimizedAnalysisService(db, user_id="test")
    result = await service.perform_analysis("test_id", "doc_id", "security")
    
    # Verify one-shot optimization
    assert result.analysis_metadata["llm_calls_required"] == 1
    assert result.analysis_metadata["optimization"] == "one_shot_llm"
    assert len(result.components) > 0
    assert len(result.findings) > 0
```

### Integration Tests
```python
async def test_analysis_endpoint():
    response = await client.post("/analyze", json={
        "document_id": "test_doc",
        "analysis_type": "security"
    })
    
    assert response.status_code == 200
    assert response.json()["analysis_metadata"]["llm_calls_required"] == 1
```

## Monitoring

### Performance Metrics
- **LLM calls per analysis**: Should be 1
- **Analysis duration**: Faster than multi-call approach
- **Token usage**: Optimized for efficiency
- **Error rates**: Should be lower with fewer calls

### Logging
```python
logger.info("One-shot analysis completed", {
    'llm_calls_required': 1,
    'llm_calls_saved': 3,
    'performance_improvement': '75%+ reduction in LLM calls'
})
```

## Troubleshooting

### Common Issues

#### Empty LLM Response
- **Check**: API key validity and rate limits
- **Solution**: Verify OpenAI API access and quotas

#### JSON Parse Errors
- **Check**: LLM response format
- **Solution**: System prompt ensures JSON structure

#### Timeout Issues
- **Check**: Network connectivity and model response time
- **Solution**: GPT-4o has better reliability than GPT-5

### Debug Mode
```python
# Enable verbose logging
logger.info(f"Raw LLM response preview: {raw_result[:500]}")
```

## Migration Guide

### For Existing Code
No changes required - all existing code works with optimized service.

### For New Development
Use `OptimizedAnalysisService` directly:

```python
from app.services.optimized_analysis_service import OptimizedAnalysisService

service = OptimizedAnalysisService(db, user_id=user_id)
result = await service.perform_analysis(analysis_id, document_id, analysis_type)
```

## Future Enhancements

### Potential Improvements
- **Model selection**: Dynamic model choice based on document complexity
- **Batch processing**: Multiple documents in single call
- **Caching**: Reuse analysis for similar documents
- **Parallel processing**: Multiple one-shot analyses concurrently

### Performance Monitoring
- **Metrics dashboard**: Real-time performance tracking
- **Cost analysis**: API usage and cost optimization
- **Quality metrics**: Analysis quality vs. performance

## Conclusion

The one-shot LLM optimization provides significant performance improvements while maintaining comprehensive security analysis capabilities. All existing functionality is preserved with enhanced speed and efficiency.

For questions or issues, refer to the implementation in:
- `backend/app/services/optimized_llm_service.py`
- `backend/app/services/optimized_analysis_service.py`
- `backend/app/routers/analysis.py`
