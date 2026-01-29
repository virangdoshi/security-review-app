# Testing Guide for One-Shot Optimization

## Overview

This guide covers testing the one-shot LLM optimization implementation, including unit tests, integration tests, and performance validation.

## Test Structure

### Unit Tests
- **Location**: `backend/test_one_shot_optimization.py`
- **Purpose**: Test individual components and methods
- **Coverage**: OptimizedLLMService, OptimizedAnalysisService

### Integration Tests  
- **Location**: `backend/test_integration_optimized.py`
- **Purpose**: Test complete API endpoints and workflows
- **Coverage**: All routers, background tasks, error handling

### Performance Tests
- **Location**: `backend/test_performance_optimization.py` (to be created)
- **Purpose**: Validate performance improvements
- **Coverage**: LLM call counts, response times, token usage

## Running Tests

### Prerequisites
```bash
# Install test dependencies
cd backend
source venv/bin/activate
pip install pytest pytest-asyncio pytest-mock httpx

# Set up test environment
export DATABASE_URL="sqlite:///./test.db"
export OPENAI_API_KEY="test_key"
```

### Run All Tests
```bash
# Run unit tests
pytest test_one_shot_optimization.py -v

# Run integration tests
pytest test_integration_optimized.py -v

# Run all tests with coverage
pytest test_*_optimized.py -v --cov=app.services --cov=app.routers
```

### Run Specific Tests
```bash
# Test one-shot performance
pytest test_one_shot_optimization.py::TestOneShotOptimization::test_one_shot_analysis_performance -v

# Test API endpoints
pytest test_integration_optimized.py::TestOneShotIntegration::test_analysis_endpoint_uses_optimized_service -v

# Test error handling
pytest test_integration_optimized.py::TestOneShotIntegration::test_error_handling_optimized_service -v
```

## Test Categories

### 1. Performance Tests

#### One-Shot Analysis Performance
```python
@pytest.mark.asyncio
async def test_one_shot_analysis_performance():
    """Verify single LLM call instead of multiple calls"""
    # Mock LLM service
    with patch.object(service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
        # Perform analysis
        result = await service.perform_analysis(analysis_id, document_id, "security")
        
        # Verify single call
        assert mock_analysis.call_count == 1
        assert result.analysis_metadata["llm_calls_required"] == 1
        assert result.analysis_metadata["llm_calls_saved"] == 3
```

#### Response Time Validation
```python
@pytest.mark.asyncio
async def test_response_time_optimization():
    """Verify analysis completes faster with one-shot approach"""
    start_time = datetime.utcnow()
    result = await service.perform_analysis(analysis_id, document_id, "security")
    end_time = datetime.utcnow()
    
    duration = (end_time - start_time).total_seconds()
    assert duration < 30  # Should complete within 30 seconds
```

### 2. Functional Tests

#### Comprehensive Analysis Results
```python
@pytest.mark.asyncio
async def test_comprehensive_analysis_results():
    """Verify one-shot analysis produces all required components"""
    result = await service.perform_analysis(analysis_id, document_id, "security")
    
    # Verify all analysis components present
    assert len(result.components) > 0
    assert len(result.threats) > 0  
    assert len(result.findings) > 0
    assert result.document_summary is not None
    assert result.summary is not None
```

#### Context Optimization
```python
@pytest.mark.asyncio
async def test_context_optimization():
    """Verify context is optimized for token efficiency"""
    context_chunks = await service._collect_minimal_context()
    
    # Should limit to top 8 chunks
    assert len(context_chunks) <= 8
    
    # Each chunk should be content-limited
    for chunk in context_chunks:
        assert len(chunk['content']) <= 400
```

### 3. Integration Tests

#### API Endpoint Testing
```python
def test_analysis_endpoint_uses_optimized_service(client):
    """Test main analysis endpoint uses optimized service"""
    with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service:
        response = client.post("/analyze", json={
            "document_id": "test_doc",
            "analysis_type": "security",
            "options": {"sync": True}
        })
    
    assert response.status_code == 200
    result = response.json()
    assert result["analysis_metadata"]["optimization"] == "one_shot_llm"
```

#### Integration Router Testing
```python
def test_confluence_integration_uses_optimized_service(client):
    """Test Confluence integration uses optimized service"""
    with patch('app.routers.confluence.OptimizedAnalysisService') as mock_service:
        response = client.post("/save-to-confluence", json={
            "analysis_id": "test_id",
            "space_key": "TEST"
        })
    
    assert response.status_code == 200
    mock_service.get_analysis.assert_called_with("test_id")
```

### 4. Error Handling Tests

#### Empty Response Handling
```python
@pytest.mark.asyncio
async def test_empty_response_handling():
    """Test graceful handling of empty LLM responses"""
    with patch.object(service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
        mock_analysis.return_value = {"raw_output": ""}
        
        result = await service.perform_analysis(analysis_id, document_id, "security")
        
        # Should handle gracefully with error finding
        assert len(result.findings) >= 1
        assert "temporarily unavailable" in result.findings[0].title.lower()
```

#### Service Failure Handling
```python
def test_service_failure_handling(client):
    """Test graceful handling of service failures"""
    with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service:
        mock_service.return_value.perform_analysis.side_effect = Exception("Service error")
        
        response = client.post("/analyze", json={
            "document_id": "test_doc",
            "analysis_type": "security"
        })
    
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "failed"
```

## Performance Validation

### Metrics to Track

#### LLM Call Metrics
- **Calls per analysis**: Should be exactly 1
- **Calls saved**: Should be 3+ (vs traditional approach)
- **Token usage**: Optimized for efficiency

#### Response Time Metrics
- **Analysis duration**: Should be < 30 seconds
- **API response time**: Should be < 5 seconds for status checks
- **Background task completion**: Should be < 60 seconds

#### Quality Metrics
- **Components extracted**: Should be > 0 for meaningful documents
- **Threats identified**: Should be > 0 for security-relevant documents
- **Findings generated**: Should be > 0 for documents with security issues
- **Confidence score**: Should be > 0.3 for valid analyses

### Performance Test Script
```python
import time
import asyncio
from app.services.optimized_analysis_service import OptimizedAnalysisService

async def benchmark_analysis():
    """Benchmark analysis performance"""
    service = OptimizedAnalysisService(db, user_id="benchmark")
    
    start_time = time.time()
    result = await service.perform_analysis("bench_id", "doc_id", "security")
    end_time = time.time()
    
    duration = end_time - start_time
    
    print(f"Analysis completed in {duration:.2f} seconds")
    print(f"LLM calls required: {result.analysis_metadata['llm_calls_required']}")
    print(f"LLM calls saved: {result.analysis_metadata['llm_calls_saved']}")
    print(f"Components found: {len(result.components)}")
    print(f"Threats found: {len(result.threats)}")
    print(f"Findings found: {len(result.findings)}")
    print(f"Confidence score: {result.confidence_score}")
    
    return {
        "duration": duration,
        "llm_calls": result.analysis_metadata["llm_calls_required"],
        "components": len(result.components),
        "threats": len(result.threats),
        "findings": len(result.findings),
        "confidence": result.confidence_score
    }

# Run benchmark
results = asyncio.run(benchmark_analysis())
```

## Test Data Management

### Mock Data
```python
# Mock LLM response for consistent testing
MOCK_ANALYSIS_RESPONSE = {
    "components": [
        {
            "id": "comp_1",
            "name": "Web Application",
            "type": "frontend",
            "description": "React-based web application",
            "trust_boundary": "external",
            "technologies": ["React", "TypeScript"],
            "data_classification": "public"
        }
    ],
    "threats": [
        {
            "id": "threat_1",
            "category": "Spoofing",
            "title": "Authentication Bypass",
            "description": "Attacker could bypass authentication",
            "component": "Web Application",
            "likelihood": "medium",
            "impact": "high",
            "risk_score": 7.5,
            "mitigation": "Implement MFA",
            "attack_vector": "Credential stuffing",
            "cwe_ids": ["CWE-287"],
            "mitre_techniques": ["T1110"]
        }
    ],
    "findings": [
        {
            "id": "finding_1",
            "title": "Missing Authentication",
            "description": "Application lacks authentication",
            "severity": "critical",
            "priority": "P0",
            "component": "Web Application",
            "recommendation": "Implement authentication",
            "evidence": "No auth endpoints found",
            "owasp_category": "A07:2021",
            "cwe_ids": ["CWE-287"],
            "cvss_score": 9.8
        }
    ],
    "document_summary": {
        "purpose": "Security assessment",
        "scope": "Web application analysis",
        "key_components": ["Web Application"],
        "data_flows": ["User to App"],
        "trust_boundaries": ["External"],
        "existing_controls": ["HTTPS"],
        "security_posture": "weak"
    }
}
```

### Test Documents
```python
# Sample test document content
TEST_DOCUMENT_CONTENT = """
# Web Application Security Assessment

## Overview
This document describes a React-based web application with user authentication and data processing capabilities.

## Architecture
- Frontend: React with TypeScript
- Backend: Node.js with Express
- Database: PostgreSQL
- Authentication: JWT tokens

## Security Considerations
- User authentication required for sensitive operations
- Data encryption in transit with HTTPS
- Input validation implemented
- Session management with secure cookies
"""
```

## Continuous Testing

### CI/CD Integration
```yaml
# .github/workflows/test-optimization.yml
name: Test One-Shot Optimization

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.12'
    
    - name: Install dependencies
      run: |
        cd backend
        pip install -r requirements.txt
        pip install pytest pytest-asyncio pytest-mock
    
    - name: Run unit tests
      run: |
        cd backend
        pytest test_one_shot_optimization.py -v --cov=app.services
    
    - name: Run integration tests
      run: |
        cd backend
        pytest test_integration_optimized.py -v --cov=app.routers
    
    - name: Performance validation
      run: |
        cd backend
        python -c "
        import asyncio
        from test_one_shot_optimization import TestOneShotOptimization
        test = TestOneShotOptimization()
        asyncio.run(test.test_one_shot_analysis_performance())
        "
```

### Performance Monitoring
```python
# Performance monitoring script
import time
import statistics
from datetime import datetime

class PerformanceMonitor:
    def __init__(self):
        self.metrics = []
    
    def record_analysis(self, duration, llm_calls, components, threats, findings):
        self.metrics.append({
            "timestamp": datetime.utcnow(),
            "duration": duration,
            "llm_calls": llm_calls,
            "components": components,
            "threats": threats,
            "findings": findings
        })
    
    def get_stats(self):
        if not self.metrics:
            return {}
        
        durations = [m["duration"] for m in self.metrics]
        return {
            "total_analyses": len(self.metrics),
            "avg_duration": statistics.mean(durations),
            "min_duration": min(durations),
            "max_duration": max(durations),
            "avg_llm_calls": statistics.mean([m["llm_calls"] for m in self.metrics]),
            "total_components": sum([m["components"] for m in self.metrics]),
            "total_threats": sum([m["threats"] for m in self.metrics]),
            "total_findings": sum([m["findings"] for m in self.metrics])
        }
```

## Troubleshooting Tests

### Common Issues

#### Test Database Issues
```bash
# Reset test database
rm -f test.db
python -c "from app.database import engine; from app.database import Base; Base.metadata.create_all(bind=engine)"
```

#### Mock Service Issues
```python
# Ensure proper mock setup
mock_service = MagicMock()
mock_service.perform_analysis = AsyncMock(return_value=mock_response)
# Don't forget to await async mocks
```

#### Async Test Issues
```python
# Use pytest-asyncio for async tests
@pytest.mark.asyncio
async def test_async_function():
    result = await some_async_function()
    assert result is not None
```

### Debug Mode
```python
# Enable debug logging in tests
import logging
logging.basicConfig(level=logging.DEBUG)

# Or use pytest flags
pytest test_one_shot_optimization.py -v -s --log-cli-level=DEBUG
```

## Best Practices

### Test Organization
- Group related tests in classes
- Use descriptive test names
- Mock external dependencies
- Test both success and failure scenarios

### Performance Testing
- Measure actual performance, not just functionality
- Test with realistic data sizes
- Monitor resource usage
- Set performance thresholds

### Integration Testing
- Test complete workflows
- Verify all endpoints use optimized service
- Test error handling and edge cases
- Validate response formats

This testing guide ensures comprehensive validation of the one-shot optimization implementation while maintaining code quality and performance standards.
