"""
Main FastAPI Application Entry Point

Fixed import issue - added IntegrationCredentialsTable import
"""

import asyncio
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

# Load environment variables from .env file FIRST (root and backend/.env)
load_dotenv()
_load_backend_env = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env")
if os.path.isfile(_load_backend_env):
    load_dotenv(_load_backend_env)

# Configure logging (stdout always; optional file for self-hosted / VM deployments)
log_level = os.getenv("LOG_LEVEL", "INFO").upper()
_log_handlers: list[logging.Handler] = [logging.StreamHandler()]
if os.getenv("LOG_TO_FILE", "false").lower() in ("1", "true", "yes"):
    _log_path = os.getenv("LOG_FILE_PATH", "backend.log")
    try:
        _log_handlers.append(logging.FileHandler(_log_path))
    except OSError:
        pass  # configured below after basicConfig
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
    handlers=_log_handlers,
)
if (
    os.getenv("LOG_TO_FILE", "false").lower() in ("1", "true", "yes")
    and len(_log_handlers) == 1
):
    logging.getLogger(__name__).warning(
        "LOG_TO_FILE enabled but file handler could not be created; stderr only"
    )
logger = logging.getLogger(__name__)

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import trusted_host_list
from app.rate_limit import limiter


async def _run_startup_indexing_background() -> None:
    """Heavy Confluence/Pinecone work — must not block ASGI lifespan or Uvicorn never binds /health."""
    try:
        from app.services.indexing_service import IndexingService

        startup_stats = await IndexingService.perform_startup_indexing()
        summary = IndexingService.get_indexing_summary(startup_stats)
        logger.info("✅ Background startup indexing complete: %s", summary)
    except Exception as e:
        logger.exception("❌ Background startup indexing failed: %s", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("🚀 Application startup - Initializing services...")
    
    try:
        from app.config import validate_production_settings

        validate_production_settings()

        # Initialize database
        from app.database import SessionLocal, init_db
        await init_db()
        logger.info("✅ Database initialized successfully")

        # Local-dev default admin (admin/admin) for frontend auto-login — skipped in prod.
        try:
            from app.services import user_service

            with SessionLocal() as db:
                user_service.ensure_dev_default_admin(db)
        except Exception:
            logger.exception("Failed to ensure default admin user")

        # Index knowledge integrations and Pinecone; re-ingest SQL uploads missing from vectors
        skip_indexing = os.getenv("SKIP_STARTUP_INDEXING", "false").lower() in (
            "1", "true", "yes",
        )
        if skip_indexing:
            logger.warning(
                "SKIP_STARTUP_INDEXING is set — skipping startup document indexing (Pinecone/integrations)"
            )
        else:
            # Run indexing in the background so the server accepts traffic immediately.
            # Awaiting here blocked /health for minutes (Confluence + embeddings), which broke start scripts and probes.
            app.state.startup_indexing_task = asyncio.create_task(_run_startup_indexing_background())
            logger.info(
                "🔄 Startup indexing running in background — API ready (set SKIP_STARTUP_INDEXING=true to skip entirely)"
            )

        logger.info("🌐 Application ready to serve requests")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize application: {e}")
        raise
    
    yield

    # Shutdown
    task = getattr(app.state, "startup_indexing_task", None)
    if task is not None and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        logger.info("Cancelled background startup indexing task")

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

# Rate limiting (shared limiter for routers in app.rate_limit)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Security middleware — hostnames only; see TRUSTED_HOST_ALLOW_ALL for emergency bypass
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=trusted_host_list(),
)

# CORS middleware with secure configuration
origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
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
    if os.getenv("ENABLE_HSTS", "false").lower() in ("1", "true", "yes"):
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains; preload"
        )
    response.headers["Permissions-Policy"] = (
        "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()"
    )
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
    # DISABLED: Consuming body causes issues with FastAPI request parsing
    body_info = {}
    """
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
    """
    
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

@app.get("/health/live")
async def health_live():
    """Liveness probe — no database; use for orchestrator health checks."""
    return {"status": "alive", "service": "backend"}


# Health check endpoint (readiness: database)
@app.get("/health")
@app.get("/health/ready")
async def health_check():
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

# Integrations endpoints are served by knowledge_integrations router at /api/integrations
# (list, document-types, index-stats) to ensure real data from DB and Pinecone.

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
