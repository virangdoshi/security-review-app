"""
Minimal standalone server with mock endpoints.
NOT used by start-debug.sh or production (which use app.main:app).
For real API with DB/Pinecone, run: uvicorn app.main:app --host 0.0.0.0 --port 8000
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import time

class FetchRequest(BaseModel):
    url: str

app = FastAPI(
    title="Security Design Review Assistant API (minimal mock)",
    description="Minimal mock server. Use app.main for full API.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Enhanced CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001", 
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001"
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=[
        "accept",
        "accept-language",
        "content-language",
        "content-type",
        "authorization",
        "x-requested-with",
        "x-forwarded-for",
        "x-forwarded-host",
        "x-forwarded-proto",
        "origin",
        "user-agent",
        "referer",
        "sec-fetch-dest",
        "sec-fetch-mode",
        "sec-fetch-site",
        "sec-ch-ua",
        "sec-ch-ua-mobile",
        "sec-ch-ua-platform"
    ],
    expose_headers=[
        "content-length",
        "content-encoding",
        "content-type",
        "x-request-id",
        "x-response-time"
    ]
)

@app.get("/")
async def root():
    return {
        "message": "Backend service is running",
        "status": "healthy",
        "service": "backend",
        "cors_enabled": True,
        "debug_mode": True,
        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "backend",
        "cors_enabled": True,
        "debug_mode": True,
        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    }

@app.get("/api/integrations")
async def get_integrations():
    """Get available integrations"""
    return {
        "integrations": [
            {
                "id": "confluence-main",
                "name": "Confluence",
                "type": "knowledge_base", 
                "status": "connected",
                "description": "Knowledge base integration",
                "icon": "C",
                "color": "blue"
            },
            {
                "id": "jira-main",
                "name": "JIRA", 
                "type": "issue_tracking",
                "status": "connected",
                "description": "Issue tracking integration",
                "icon": "J",
                "color": "orange"
            }
        ]
    }

@app.get("/api/integrations/document-types")
async def get_document_types():
    """Get available document types"""
    return {
        "document_types": [
            {"id": "security_review", "name": "Security Review"},
            {"id": "network_assessment", "name": "Network Assessment"},
            {"id": "api_guidelines", "name": "API Guidelines"},
            {"id": "architecture_doc", "name": "Architecture Document"},
            {"id": "compliance_report", "name": "Compliance Report"}
        ]
    }

@app.get("/api/integrations/index-stats")
async def get_index_stats():
    """Get indexing statistics"""
    return {
        "total_documents": 1247,
        "indexed_documents": 1198,
        "pending_documents": 49,
        "last_indexed": "2026-01-29T01:30:00.000Z",
        "index_size_mb": 256.7,
        "processing_queue": 12
    }

@app.options("/api/integrations/{integration_name}/connect")
async def connect_integration_options(integration_name: str):
    """Handle preflight requests for integration connection"""
    return JSONResponse(
        status_code=200,
        content={"message": "CORS preflight request successful"}
    )

@app.post("/api/integrations/{integration_name}/connect")
async def connect_integration(integration_name: str):
    """Connect to a knowledge base integration"""
    return {
        "message": f"Successfully connected to {integration_name}",
        "integration_type": "confluence",
        "status": "connected",
        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    }

@app.post("/api/documents/upload")
async def upload_document():
    """Upload document endpoint"""
    return {
        "id": f"doc-{int(time.time())}",
        "filename": "test-document.pdf",
        "document_type": "pdf",
        "uploaded_at": time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
        "size_bytes": 1024000,
        "status": "uploaded"
    }

@app.get("/api/documents/search")
async def search_documents(q: str = ""):
    """Search documents endpoint"""
    # Mock search results
    mock_documents = [
        {
            "id": "doc-1",
            "filename": "Security Architecture Review.pdf",
            "content": "This document contains a comprehensive security architecture review including authentication mechanisms, authorization controls, and data protection measures.",
            "metadata": {
                "title": "Security Architecture Review",
                "type": "security_review",
                "created_at": "2026-01-20T10:00:00.000Z"
            }
        },
        {
            "id": "doc-2", 
            "filename": "Network Security Assessment.docx",
            "content": "Network security assessment covering firewall configurations, intrusion detection systems, and network segmentation strategies.",
            "metadata": {
                "title": "Network Security Assessment",
                "type": "network_assessment",
                "created_at": "2026-01-19T14:30:00.000Z"
            }
        },
        {
            "id": "doc-3",
            "filename": "API Security Guidelines.md",
            "content": "Guidelines for implementing secure API endpoints including authentication, rate limiting, and input validation.",
            "metadata": {
                "title": "API Security Guidelines",
                "type": "guidelines",
                "created_at": "2026-01-18T09:15:00.000Z"
            }
        }
    ]
    
    # Filter based on search query
    if q:
        filtered_docs = [
            doc for doc in mock_documents
            if q.lower() in doc["filename"].lower() or 
               q.lower() in doc["content"].lower() or
               q.lower() in doc["metadata"]["title"].lower()
        ]
    else:
        filtered_docs = mock_documents
    
    return {
        "documents": filtered_docs,
        "total": len(filtered_docs),
        "query": q
    }

@app.post("/api/documents/fetch")
async def fetch_document(request: FetchRequest):
    """Fetch document from URL endpoint"""
    url = request.url
    
    if not url:
        return {"error": "URL is required"}
    
    # Mock document fetching
    return {
        "id": f"doc-{int(time.time())}",
        "filename": url.split("/")[-1] if url else "fetched-document.pdf",
        "url": url,
        "content": f"This document was fetched from {url}. It contains security-related content that has been processed for analysis.",
        "document_type": "pdf" if url.endswith(".pdf") else "markdown",
        "fetched_at": time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
        "size_bytes": 512000,
        "status": "fetched",
        "metadata": {
            "title": url.split("/")[-1] if url else "Fetched Document",
            "source_url": url,
            "type": "external_document"
        }
    }

@app.post("/api/analysis/analyze")
async def analyze_document():
    """Analyze document endpoint"""
    return {
        "analysis_id": f"analysis-{int(time.time())}",
        "document_id": "doc-123",
        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
        "status": "started",
        "confidence_score": 0.87
    }

@app.post("/api/chat/send-message")
async def send_message():
    """Chat endpoint"""
    return {
        "message": "This is a mock response from the backend. In production, this would be a real AI response.",
        "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
    }

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting FastAPI server...")
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True, log_level="debug")
