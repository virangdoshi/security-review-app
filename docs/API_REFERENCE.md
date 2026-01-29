# API Reference - One-Shot Optimized Analysis

## Overview

The security analysis API now uses one-shot LLM optimization for improved performance. All existing endpoints maintain the same interface while providing faster, more efficient analysis.

## Base URL
```
http://localhost:8000
```

## Authentication
Currently uses default user authentication. User-specific authentication will be implemented in future versions.

## Response Format

All analysis responses include optimization metadata:

```json
{
  "analysis_metadata": {
    "analysis_version": "3.0.0-optimized",
    "frameworks_used": ["STRIDE", "OWASP Top 10", "MITRE ATT&CK"],
    "optimization": "one_shot_llm",
    "llm_calls_required": 1,
    "llm_calls_saved": 3,
    "image_analysis": {
      "images_processed": 0,
      "security_relevant_images": 0
    }
  }
}
```

## Endpoints

### 1. Analyze Document

**POST** `/analyze`

Perform security analysis on a document using one-shot LLM optimization.

#### Request Body
```json
{
  "document_id": "string",
  "analysis_type": "security|threat_modeling|compliance|comprehensive|security_review",
  "options": {
    "sync": false,  // Set to true for synchronous analysis
    "custom_option": "value"
  }
}
```

#### Response (Synchronous)
```json
{
  "analysis_id": "uuid",
  "document_id": "string",
  "document_title": "string",
  "timestamp": "2026-01-29T03:45:00Z",
  "status": "completed|failed|processing",
  "components": [...],
  "threats": [...],
  "findings": [...],
  "detailed_risks": [...],
  "gap_analysis": {...},
  "summary": {...},
  "confidence_score": 0.85,
  "analysis_metadata": {
    "optimization": "one_shot_llm",
    "llm_calls_required": 1,
    "llm_calls_saved": 3
  },
  "raw_llm_output": "string"
}
```

#### Response (Asynchronous)
```json
{
  "analysis_id": "uuid",
  "document_id": "string",
  "document_title": "string",
  "timestamp": "2026-01-29T03:45:00Z",
  "status": "pending",
  "components": [],
  "threats": [],
  "findings": [],
  "detailed_risks": [],
  "gap_analysis": {...},
  "summary": {...},
  "confidence_score": 0.0,
  "analysis_metadata": {...},
  "raw_llm_output": "Analysis started..."
}
```

#### Example
```bash
curl -X POST "http://localhost:8000/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "doc_123",
    "analysis_type": "security",
    "options": {"sync": true}
  }'
```

### 2. Get Analysis Result

**GET** `/analyze/{analysis_id}`

Retrieve the results of a completed analysis.

#### Parameters
- `analysis_id` (path): UUID of the analysis

#### Response
```json
{
  "analysis_id": "uuid",
  "document_id": "string",
  "document_title": "string",
  "timestamp": "2026-01-29T03:45:00Z",
  "status": "completed",
  "components": [
    {
      "id": "string",
      "name": "string",
      "type": "database|api|auth|cache|frontend|etc",
      "description": "string",
      "trust_boundary": "internal|external|dmz",
      "technologies": ["string"],
      "data_classification": "public|internal|confidential|restricted"
    }
  ],
  "threats": [
    {
      "id": "string",
      "category": "Spoofing|Tampering|Repudiation|Information Disclosure|Denial of Service|Elevation of Privilege",
      "title": "string",
      "description": "string",
      "component": "string",
      "likelihood": "low|medium|high|very_high",
      "impact": "low|medium|high|critical",
      "risk_score": 1.0,
      "mitigation": "string",
      "attack_vector": "string",
      "cwe_ids": ["string"],
      "mitre_techniques": ["string"]
    }
  ],
  "findings": [
    {
      "id": "string",
      "title": "string",
      "description": "string",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "component": "string",
      "recommendation": "string",
      "evidence": "string",
      "owasp_category": "A01|A02|etc",
      "cwe_ids": ["string"],
      "cvss_score": 0.0,
      "source_type": "internal_mandatory"
    }
  ],
  "detailed_risks": [...],
  "gap_analysis": {
    "missing_information": ["string"],
    "unclear_requirements": ["string"],
    "security_gaps": ["string"]
  },
  "summary": {
    "executive_summary": "string",
    "key_findings": ["string"],
    "risk_overview": {
      "critical_count": 0,
      "high_count": 0,
      "medium_count": 0,
      "low_count": 0,
      "overall_risk_level": "critical|high|medium|low"
    },
    "compliance_status": {
      "compliant_areas": ["string"],
      "non_compliant_areas": ["string"],
      "overall_status": "compliant|non_compliant|partial"
    }
  },
  "confidence_score": 0.85,
  "analysis_metadata": {
    "analysis_version": "3.0.0-optimized",
    "frameworks_used": ["STRIDE", "OWASP Top 10", "MITRE ATT&CK"],
    "optimization": "one_shot_llm",
    "llm_calls_required": 1,
    "llm_calls_saved": 3,
    "image_analysis": {
      "images_processed": 0,
      "security_relevant_images": 0
    }
  },
  "raw_llm_output": "string"
}
```

#### Example
```bash
curl -X GET "http://localhost:8000/analyze/550e8400-e29b-41d4-a716-446655440000"
```

### 3. Get Analysis Status

**GET** `/analyze/{analysis_id}/status`

Get the current status of an analysis.

#### Parameters
- `analysis_id` (path): UUID of the analysis

#### Response
```json
{
  "analysis_id": "uuid",
  "status": "pending|processing|completed|failed",
  "findings_count": 5,
  "components_count": 3,
  "confidence_score": 0.85,
  "started_at": "2026-01-29T03:45:00Z",
  "completed_at": "2026-01-29T03:47:00Z",
  "message": "Analysis completed successfully"
}
```

#### Example
```bash
curl -X GET "http://localhost:8000/analyze/550e8400-e29b-41d4-a716-446655440000/status"
```

### 4. List Analyses

**GET** `/analyses`

List all analyses with pagination.

#### Parameters
- `skip` (query, optional): Number of analyses to skip (default: 0)
- `limit` (query, optional): Maximum number of analyses to return (default: 50)

#### Response
```json
[
  {
    "analysis_id": "uuid",
    "document_id": "string",
    "document_title": "string",
    "timestamp": "2026-01-29T03:45:00Z",
    "status": "completed",
    "components": [...],
    "threats": [...],
    "findings": [...],
    "detailed_risks": [...],
    "gap_analysis": {...},
    "summary": {...},
    "confidence_score": 0.85,
    "analysis_metadata": {...},
    "raw_llm_output": "string"
  }
]
```

#### Example
```bash
curl -X GET "http://localhost:8000/analyses?skip=0&limit=10"
```

### 5. Delete Analysis

**DELETE** `/analyses/{analysis_id}`

Delete an analysis by ID.

#### Parameters
- `analysis_id` (path): UUID of the analysis

#### Response
```json
{
  "message": "Analysis deleted successfully"
}
```

#### Example
```bash
curl -X DELETE "http://localhost:8000/analyses/550e8400-e29b-41d4-a716-446655440000"
```

## Integration Endpoints

### 6. Save to Confluence

**POST** `/save-to-confluence`

Save analysis results to a Confluence page.

#### Request Body
```json
{
  "analysis_id": "uuid",
  "space_key": "string",
  "page_title": "string",
  "parent_page_id": "string",
  "include_sections": ["summary", "findings", "threats", "components", "recommendations"],
  "custom_content": "string"
}
```

#### Response
```json
{
  "message": "Analysis saved to Confluence successfully",
  "page_id": "string",
  "page_url": "https://your-domain.atlassian.net/wiki/pages/123456",
  "timestamp": "2026-01-29T03:45:00Z"
}
```

#### Example
```bash
curl -X POST "http://localhost:8000/save-to-confluence" \
  -H "Content-Type: application/json" \
  -d '{
    "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
    "space_key": "SEC",
    "page_title": "Security Analysis Report"
  }'
```

### 7. Export Analysis

**POST** `/export`

Export analysis results to PDF or DOCX format.

#### Request Body
```json
{
  "analysis_id": "uuid",
  "format": "pdf|docx",
  "audience": "executive|technical|security|compliance",
  "include_sections": ["summary", "findings", "threats", "components", "recommendations"],
  "custom_options": {}
}
```

#### Response
```json
{
  "message": "Export completed successfully",
  "download_url": "http://localhost:8000/downloads/analysis_550e8400-e29b-41d4-a716-446655440000.pdf",
  "file_id": "string",
  "timestamp": "2026-01-29T03:45:00Z"
}
```

#### Example
```bash
curl -X POST "http://localhost:8000/export" \
  -H "Content-Type: application/json" \
  -d '{
    "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
    "format": "pdf",
    "audience": "technical"
  }'
```

### 8. Create Jira Tickets

**POST** `/create-jira-tickets`

Create Jira tickets for security findings.

#### Request Body
```json
{
  "analysis_id": "uuid",
  "project_key": "string",
  "issue_type": "Bug|Task|Story",
  "priority": "Highest|High|Medium|Low",
  "assignee": "string",
  "labels": ["string"]
}
```

#### Response
```json
{
  "message": "Jira tickets created successfully",
  "tickets_created": 3,
  "ticket_urls": [
    "https://your-domain.atlassian.net/browse/SEC-123",
    "https://your-domain.atlassian.net/browse/SEC-124"
  ],
  "timestamp": "2026-01-29T03:45:00Z"
}
```

#### Example
```bash
curl -X POST "http://localhost:8000/create-jira-tickets" \
  -H "Content-Type: application/json" \
  -d '{
    "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
    "project_key": "SEC",
    "issue_type": "Bug"
  }'
```

## Error Responses

All endpoints return consistent error responses:

```json
{
  "detail": "Error message description"
}
```

### Common Error Codes

#### 400 Bad Request
```json
{
  "detail": "document_id is required and cannot be empty"
}
```

#### 404 Not Found
```json
{
  "detail": "Analysis not found"
}
```

#### 500 Internal Server Error
```json
{
  "detail": "Analysis service temporarily unavailable"
}
```

## Performance Characteristics

### One-Shot Optimization Benefits

#### Response Times
- **Analysis initiation**: < 1 second
- **Synchronous analysis**: 10-30 seconds (vs 60-120 seconds traditional)
- **Asynchronous analysis**: < 1 second to start, 10-30 seconds to complete
- **Status checks**: < 1 second

#### LLM Usage
- **Calls per analysis**: 1 (vs 4+ traditional)
- **Token efficiency**: Optimized prompts reduce token usage
- **Cost reduction**: ~75% reduction in API costs

#### Quality Metrics
- **Components extracted**: Comprehensive coverage
- **Threats identified**: STRIDE-based analysis
- **Findings generated**: OWASP Top 10 focused
- **Confidence scores**: 0.3-0.95 range

## Rate Limiting

- **Analysis endpoint**: 10 requests per minute
- **Other endpoints**: Standard rate limits apply

## SDK Examples

### Python
```python
import requests

# Analyze document
response = requests.post("http://localhost:8000/analyze", json={
    "document_id": "doc_123",
    "analysis_type": "security",
    "options": {"sync": True}
})

analysis = response.json()
print(f"LLM calls required: {analysis['analysis_metadata']['llm_calls_required']}")
print(f"Findings: {len(analysis['findings'])}")
```

### JavaScript
```javascript
// Analyze document
const response = await fetch('http://localhost:8000/analyze', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    document_id: 'doc_123',
    analysis_type: 'security',
    options: { sync: true }
  })
});

const analysis = await response.json();
console.log(`LLM calls required: ${analysis.analysis_metadata.llm_calls_required}`);
console.log(`Findings: ${analysis.findings.length}`);
```

## Migration Notes

### From Previous Version
No breaking changes - all existing code continues to work:

```python
# This code works exactly the same but now uses one-shot optimization
response = requests.post("/analyze", json={
    "document_id": "doc_123",
    "analysis_type": "security"
})
```

### Performance Monitoring
Monitor the `analysis_metadata` field in responses to track optimization benefits:

```python
metadata = analysis['analysis_metadata']
print(f"Optimization: {metadata['optimization']}")
print(f"LLM calls saved: {metadata['llm_calls_saved']}")
```

## Support

For questions about the one-shot optimization or API usage:
- Check the implementation: `backend/app/services/optimized_analysis_service.py`
- Review the testing guide: `docs/TESTING_GUIDE.md`
- Consult the optimization guide: `docs/ONE_SHOT_OPTIMIZATION_GUIDE.md`
