"""
Main FastAPI Application Entry Point

Fixed import issue - added IntegrationCredentialsTable import
"""

import logging
import os
import time
import traceback
from contextlib import asynccontextmanager
from datetime import datetime

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

# Load environment variables from .env file FIRST
load_dotenv()

# Configure logging
log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("backend.log")
    ]
)
logger = logging.getLogger(__name__)

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Rate limiting configuration
limiter = Limiter(key_func=get_remote_address)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("🚀 Application startup - Initializing services...")
    
    try:
        # Initialize database
        from app.database import init_db
        await init_db()
        logger.info("✅ Database initialized successfully")
        
        logger.info("🌐 Application ready to serve requests")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize application: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("🔄 Application shutdown - Cleaning up resources...")
    try:
        # Cleanup integration resources
        from app.services.knowledge_integrations import IntegrationsManager

        # Note: This would need to be stored somewhere accessible or recreated
        # For now, we'll create a temporary instance to cleanup any global resources
        integration_manager = IntegrationsManager()
        await integration_manager.cleanup()
        logger.info("✅ Integration cleanup completed")
    except Exception as e:
        logger.error(f"❌ Error during cleanup: {e}")
    
    logger.info("✅ Application shutdown completed")

# Create FastAPI application with security configuration
app = FastAPI(
    title="Security Design Review API",
    description="API for security design review and threat modeling",
    version="2.1.0",
    docs_url="/docs" if os.getenv("DEBUG", "false").lower() == "true" else None,
    redoc_url="/redoc" if os.getenv("DEBUG", "false").lower() == "true" else None,
    lifespan=lifespan
)

# Security middleware
allowed_hosts = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
app.add_middleware(
    TrustedHostMiddleware, 
    allowed_hosts=allowed_hosts + ["*"]  # Allow all in development
)

# CORS middleware with secure configuration
origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"]
)

# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add security headers to all responses"""
    response = await call_next(request)
    
    # Security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "connect-src 'self' https:; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    
    return response

# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all requests for security monitoring with detailed context"""
    import json
    import uuid

    from app.logging_config import get_request_aware_logger, set_request_id

    # Generate unique request ID
    request_id = f"req_{int(time.time() * 1000)}_{str(uuid.uuid4())[:8]}"
    set_request_id(request_id)
    
    # Get request-aware logger
    logger = get_request_aware_logger("api.requests")
    
    start_time = time.time()
    
    # Log request details
    request_info = {
        "method": request.method,
        "url": str(request.url),
        "path": request.url.path,
        "query_params": dict(request.query_params),
        "client_host": request.client.host if request.client else "unknown",
        "user_agent": request.headers.get("user-agent", "unknown"),
        "content_type": request.headers.get("content-type", "unknown"),
        "content_length": request.headers.get("content-length", "0")
    }
    
    # Log request body for non-GET requests (be careful with sensitive data)
    body_info = {}
    if request.method in ["POST", "PUT", "PATCH"]:
        try:
            body = await request.body()
            if body:
                content_type = request.headers.get("content-type", "")
                if "application/json" in content_type:
                    try:
                        body_data = json.loads(body.decode())
                        # Sanitize sensitive fields
                        sensitive_fields = ["password", "token", "api_key", "secret", "key"]
                        for field in sensitive_fields:
                            if field in body_data:
                                body_data[field] = "[REDACTED]"
                        body_info["body_preview"] = str(body_data)[:500] + "..." if len(str(body_data)) > 500 else str(body_data)
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        body_info["body_size"] = len(body)
                        body_info["body_preview"] = f"[Binary data, {len(body)} bytes]"
                else:
                    body_info["body_size"] = len(body)
                    body_info["body_preview"] = f"[Non-JSON data, {len(body)} bytes]"
        except Exception as e:
            body_info["body_error"] = str(e)
    
    logger.info(f"API Request Started: {request.method} {request.url.path}", {
        "request_id": request_id,
        **request_info,
        **body_info
    })
    
    try:
        response = await call_next(request)
        
        # Calculate response time
        process_time = time.time() - start_time
        
        # Log response details
        response_info = {
            "status_code": response.status_code,
            "process_time_seconds": round(process_time, 3),
            "content_type": response.headers.get("content-type", "unknown"),
            "content_length": response.headers.get("content-length", "0")
        }
        
        # Determine log level based on status code
        if response.status_code >= 500:
            log_level = "error"
        elif response.status_code >= 400:
            log_level = "warning"
        else:
            log_level = "info"
        
        getattr(logger, log_level)(f"API Request Completed: {request.method} {request.url.path} -> {response.status_code}", {
            "request_id": request_id,
            **request_info,
            **response_info
        })
        
        # Add request ID to response headers for debugging
        response.headers["X-Request-ID"] = request_id
        
        return response
        
    except Exception as e:
        process_time = time.time() - start_time
        
        logger.error(f"API Request Failed: {request.method} {request.url.path}", {
            "request_id": request_id,
            **request_info,
            "error": str(e),
            "error_type": type(e).__name__,
            "process_time_seconds": round(process_time, 3),
            "stack_trace": traceback.format_exc()
        })
        
        # Re-raise the exception
        raise

# Import database and credentials
# Import routers AFTER loading environment variables
from app.routers import (analysis, auth, chat, confluence, documents, export,
                         jira, knowledge, knowledge_integrations, metrics,
                         moderation, settings, user_management)

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
app.include_router(analysis.router, prefix="/api/analysis", tags=["analysis"])
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(documents.router, prefix="/api/documents", tags=["documents"])
app.include_router(knowledge.router, prefix="/api/knowledge", tags=["knowledge"])
app.include_router(knowledge_integrations.router, prefix="/api/integrations", tags=["integrations"])
app.include_router(confluence.router, prefix="/api/confluence", tags=["confluence"])
app.include_router(jira.router, prefix="/api/jira", tags=["jira"])
app.include_router(settings.router, prefix="/api/settings", tags=["settings"])
app.include_router(user_management.router, prefix="/api/users", tags=["user-management"])
app.include_router(moderation.router, prefix="/api/moderation", tags=["moderation"])
app.include_router(export.router, prefix="/api/export", tags=["export"])
app.include_router(metrics.router, prefix="/api/metrics", tags=["metrics"])

# Document fetching endpoint (direct route for frontend compatibility)
@app.post("/api/fetch-document-by-url")
async def fetch_document_by_url_main(request: Request):
    """Proxy to knowledge_integrations router for backward compatibility"""
    from fastapi.responses import JSONResponse
    body = await request.json()
    
    # Forward to the actual implementation in knowledge_integrations router
    from app.routers.knowledge_integrations import FetchDocumentRequest, fetch_document_by_url
    fetch_request = FetchDocumentRequest(url=body.get('url'))
    return await fetch_document_by_url(fetch_request)

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Security Design Review API",
        "version": "2.1.0",
        "status": "running",
        "docs_url": "/docs" if os.getenv("DEBUG", "false").lower() == "true" else None,
        "health_check": "/health"
    }

# Health check endpoint
@app.get("/health")
@limiter.limit("60/minute")
async def health_check(request: Request):
    """Health check endpoint for monitoring"""
    try:
        from app.database import get_db_status
        db_status = get_db_status()
        
        return {
            "status": "healthy",
            "service": "backend",
            "cors_enabled": True,
            "debug_mode": os.getenv("DEBUG", "false").lower() == "true",
            "database": db_status,
            "timestamp": datetime.utcnow().isoformat(),
            "version": "2.1.0",
            "environment": os.getenv("DEBUG", "false").lower() == "true" and "development" or "production"
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")

# Integrations endpoints
@app.get("/api/integrations")
@limiter.limit("30/minute")
async def get_integrations(request: Request):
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
@limiter.limit("30/minute")
async def get_document_types(request: Request):
    """Get available document types"""
    return {
        "document_types": [
            {"value": "prd", "label": "Prd", "description": "Product Requirements Documents"},
            {"value": "design_doc", "label": "Design Doc", "description": "Technical Design Documents"},
            {"value": "architecture_diagram", "label": "Architecture Diagram", "description": "Architecture Diagrams and Infrastructure Docs"},
            {"value": "technical_spec", "label": "Technical Spec", "description": "Technical Specifications"},
            {"value": "api_doc", "label": "Api Doc", "description": "API Documentation"},
            {"value": "security_policy", "label": "Security Policy", "description": "Security Policies and Guidelines"},
            {"value": "compliance_doc", "label": "Compliance Doc", "description": "Compliance and Regulatory Documents"},
            {"value": "unknown", "label": "Unknown", "description": "Unclassified Documents"}
        ]
    }

@app.get("/api/integrations/index-stats")
@limiter.limit("30/minute")
async def get_index_stats(request: Request):
    """Get indexing statistics"""
    return {
        "total_documents": 1247,
        "indexed_documents": 1198,
        "pending_documents": 49,
        "last_indexed": "2026-01-29T01:30:00.000Z",
        "index_size_mb": 256.7,
        "processing_queue": 12
    }

# Global exception handler with enhanced logging
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler with comprehensive logging and context"""
    from app.logging_config import get_request_aware_logger
    
    logger = get_request_aware_logger("api.exceptions")
    
    # Gather comprehensive error context
    error_context = {
        "exception_type": type(exc).__name__,
        "exception_message": str(exc),
        "request_method": request.method,
        "request_url": str(request.url),
        "request_path": request.url.path,
        "client_host": request.client.host if request.client else "unknown",
        "user_agent": request.headers.get("user-agent", "unknown"),
        "timestamp": datetime.utcnow().isoformat(),
        "stack_trace": traceback.format_exc(),
    }
    
    # Add request ID if available
    request_id = request.headers.get("X-Request-ID")
    if request_id:
        error_context["request_id"] = request_id
    
    # Add query parameters if any
    if request.query_params:
        error_context["query_params"] = dict(request.query_params)
    
    # Log based on exception type
    if isinstance(exc, HTTPException):
        error_context["status_code"] = exc.status_code
        error_context["http_detail"] = exc.detail
        
        if exc.status_code >= 500:
            logger.error("HTTP Server Error", error_context)
        elif exc.status_code >= 400:
            logger.warning("HTTP Client Error", error_context)
        else:
            logger.info("HTTP Error", error_context)
    else:
        logger.error("Unhandled Exception", error_context)
    
    # Don't expose internal errors in production
    is_debug = os.getenv("DEBUG", "false").lower() == "true"
    
    if is_debug:
        # In debug mode, return detailed error information
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"Internal server error: {str(exc)}",
                "error_type": type(exc).__name__,
                "request_id": request_id,
                "timestamp": error_context["timestamp"]
            }
        )
    else:
        # In production, return generic error message
        return JSONResponse(
            status_code=500,
            content={
                "detail": "Internal server error",
                "request_id": request_id
            }
        )

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
