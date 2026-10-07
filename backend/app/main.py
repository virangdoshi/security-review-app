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
from fastapi import Depends, FastAPI, HTTPException, Request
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

from app.config import get_settings, trusted_host_list, validate_production_settings
from app.prometheus_metrics import PrometheusMiddleware, router as prometheus_router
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


async def _stuck_analysis_cleanup_loop() -> None:
    """Periodically fail analyses stuck in pending/processing (multi-worker safe)."""
    from app.routers.analysis import _mark_stuck_analyses_as_failed

    while True:
        try:
            await asyncio.sleep(300)
            await _mark_stuck_analyses_as_failed()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Periodic stuck-analysis cleanup failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("🚀 Application startup - Initializing services...")
    
    try:
        validate_production_settings()

        # Initialize database
        from app.database import SessionLocal, init_db
        await init_db()
        logger.info("✅ Database initialized successfully")

        # Local-dev default admin (admin/admin) for frontend auto-login — skipped in prod.
        bootstrap_admin_id = None
        try:
            from app.services import user_service

            with SessionLocal() as db:
                admin = user_service.ensure_dev_default_admin(db)
                if admin is not None:
                    bootstrap_admin_id = admin.id
        except Exception:
            logger.exception("Failed to ensure default admin user")

        # Persist CONFLUENCE_*/NOTION_* into encrypted tables so startup indexing
        # and Settings → Integrations see connected sources (UI rows win if present).
        try:
            from app.credentials_service import seed_env_knowledge_credentials

            with SessionLocal() as db:
                seed_stats = seed_env_knowledge_credentials(db, bootstrap_admin_id)
            if seed_stats.get("seeded") or seed_stats.get("errors"):
                logger.info("Env knowledge credential seed: %s", seed_stats)
        except Exception:
            logger.exception("Failed to seed knowledge credentials from environment")

        # Optional OpenTelemetry (no-op unless ENABLE_OTEL=true + packages installed)
        try:
            from app.otel_bootstrap import setup_otel

            setup_otel(app)
        except Exception:
            logger.exception("OpenTelemetry bootstrap failed (continuing)")

        # Wire moderation API to the same process-wide policy used by LLMService instances.
        from app.config import get_settings as _gs

        try:
            from openai import AsyncOpenAI

            from app.routers.moderation import set_moderation_service
            from app.services.moderation_service import ModerationService

            openai_key = (os.getenv("OPENAI_API_KEY") or "").strip()
            client = AsyncOpenAI(api_key=openai_key) if openai_key else None
            set_moderation_service(ModerationService(openai_client=client))
            logger.info(
                "Moderation API wired (openai_client=%s)",
                "configured" if client else "none",
            )
        except Exception:
            logger.exception("Failed to wire moderation service")
            if _gs().is_production_like:
                raise

        from app.worker_leadership import try_acquire_leader

        is_leader = try_acquire_leader()
        app.state.is_startup_leader = is_leader

        skip_indexing = _gs().skip_startup_indexing
        if skip_indexing:
            logger.warning(
                "SKIP_STARTUP_INDEXING is set — skipping startup document indexing (Pinecone/integrations)"
            )
        elif is_leader:
            # Run indexing in the background so the server accepts traffic immediately.
            # Only one Gunicorn worker should index (shared volume flock).
            app.state.startup_indexing_task = asyncio.create_task(_run_startup_indexing_background())
            logger.info(
                "🔄 Startup indexing running in background — API ready (set SKIP_STARTUP_INDEXING=true to skip entirely)"
            )
        else:
            logger.info("Skipping startup indexing on non-leader worker")

        # uvicorn --reload kills in-flight background analyses; clear zombies so UI
        # does not sit at "processing" forever after a restart.
        try:
            from app.routers.analysis import (
                _fail_in_flight_analyses_after_restart,
                _mark_stuck_analyses_as_failed,
            )

            await _fail_in_flight_analyses_after_restart()
            # Idempotent across workers; run once here on every worker at boot.
            await _mark_stuck_analyses_as_failed()
        except Exception:
            logger.exception("In-flight analysis cleanup on startup failed (continuing)")

        if is_leader:
            app.state.stuck_cleanup_task = asyncio.create_task(_stuck_analysis_cleanup_loop())
            logger.info("🔄 Periodic stuck-analysis cleanup scheduled (every 5 minutes)")
        else:
            logger.info("Skipping periodic stuck-analysis cleanup on non-leader worker")

        logger.info("🌐 Application ready to serve requests")
        
    except Exception as e:
        logger.error(f"❌ Failed to initialize application: {e}")
        raise
    
    yield

    # Shutdown
    stuck_task = getattr(app.state, "stuck_cleanup_task", None)
    if stuck_task is not None and not stuck_task.done():
        stuck_task.cancel()
        try:
            await stuck_task
        except asyncio.CancelledError:
            pass

    task = getattr(app.state, "startup_indexing_task", None)
    if task is not None and not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        logger.info("Cancelled background startup indexing task")

    # Drain fire-and-forget analysis/indexing tasks so they don't outlive the process silently
    try:
        from app.services import task_queue

        pending = list(getattr(task_queue, "_BACKGROUND_TASKS", set()))
        for bg in pending:
            bg.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
            logger.info("Cancelled %s background task_queue jobs", len(pending))
    except Exception:
        logger.exception("Error draining background tasks on shutdown")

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

    try:
        from app.database import engine

        engine.dispose()
        logger.info("✅ Database engine disposed")
    except Exception:
        logger.exception("Error disposing database engine")
    
    logger.info("✅ Application shutdown completed")

# Create FastAPI application with security configuration
from app.config import get_settings as _get_settings_for_app

_boot_settings = _get_settings_for_app()
app = FastAPI(
    title="Security Design Review API",
    description="API for security design review and threat modeling",
    version="2.1.0",
    docs_url="/docs" if _boot_settings.docs_enabled else None,
    redoc_url="/redoc" if _boot_settings.docs_enabled else None,
    lifespan=lifespan
)

# Rate limiting (shared limiter for routers in app.rate_limit)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(PrometheusMiddleware)

# Security middleware — hostnames only; see TRUSTED_HOST_ALLOW_ALL for emergency bypass
_settings = get_settings()

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=trusted_host_list(),
)

# CORS middleware with secure configuration (never '*' with credentials)
_cors_origins = _settings.cors_origins
if _settings.is_production_like and "*" in _cors_origins:
    raise RuntimeError("ALLOWED_ORIGINS must not include '*' in production-like environments")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Request-ID"],
)

# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add security headers to all responses"""
    response = await call_next(request)

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # Drop obsolete X-XSS-Protection (harmful in modern browsers)
    if _settings.enable_hsts or _settings.is_production_like:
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
                         moderation, notion, settings, user_management)
from app.database import get_db
from app.models import User
from app.routers.auth import get_current_user
from app.routers.knowledge_integrations import FetchDocumentRequest, fetch_document_by_url
from sqlalchemy.orm import Session

# Include routers — dual-mount `/api/*` and `/api/v1/*` (same handlers).
_API_ROUTERS = [
    (auth.router, "/auth", ["authentication"]),
    (analysis.router, "/analysis", ["analysis"]),
    (chat.router, "/chat", ["chat"]),
    (documents.router, "/documents", ["documents"]),
    (knowledge.router, "/knowledge", ["knowledge"]),
    (knowledge_integrations.router, "/integrations", ["integrations"]),
    (confluence.router, "/confluence", ["confluence"]),
    (notion.router, "/notion", ["notion"]),
    (jira.router, "/jira", ["jira"]),
    (settings.router, "/settings", ["settings"]),
    (user_management.router, "/users", ["user-management"]),
    (moderation.router, "/moderation", ["moderation"]),
    (export.router, "/export", ["export"]),
    (metrics.router, "/metrics", ["metrics"]),
]
for _router, _path, _tags in _API_ROUTERS:
    app.include_router(_router, prefix=f"/api{_path}", tags=_tags)
    app.include_router(_router, prefix=f"/api/v1{_path}", tags=[f"v1-{t}" for t in _tags])

# Document fetching endpoint (direct route for frontend compatibility)
@app.post("/api/fetch-document-by-url")
@app.post("/api/v1/fetch-document-by-url")
async def fetch_document_by_url_main(
    request: FetchDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Proxy to knowledge_integrations router for backward compatibility (auth required)."""
    return await fetch_document_by_url(request, current_user, db)

# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information"""
    s = get_settings()
    return {
        "message": "Security Design Review API",
        "version": "2.1.0",
        "status": "running",
        "docs_url": "/docs" if s.docs_enabled else None,
        "health_check": "/health",
        "metrics": "/metrics",
    }

@app.get("/health/live")
async def health_live():
    """Liveness probe — no database; use for orchestrator health checks."""
    return {"status": "alive", "service": "backend"}


@app.get("/health")
@app.get("/health/ready")
async def health_check():
    """Readiness: database required; Redis and vector store reported as optional deps."""
    from fastapi import status as http_status

    s = get_settings()
    checks: dict = {}
    ready = True

    try:
        from app.database import get_db_status

        db_status = get_db_status()
        checks["database"] = db_status
        status = (
            db_status.get("status") if isinstance(db_status, dict) else None
        )
        if status not in ("healthy", "ok", "connected"):
            ready = False
    except Exception as e:
        ready = False
        checks["database"] = {"status": "unhealthy", "error": str(e)}

    # Redis (optional for core API)
    try:
        import redis  # type: ignore

        r = redis.from_url(s.redis_url, socket_connect_timeout=1)
        r.ping()
        checks["redis"] = {"status": "ok"}
    except Exception as e:
        checks["redis"] = {"status": "degraded", "error": str(e)[:200]}

    # Vector / Pinecone (optional)
    try:
        from app.services.vector_service import VectorService

        vs = VectorService()
        checks["vector"] = {
            "status": "ok" if getattr(vs, "enabled", False) else "disabled",
            "enabled": bool(getattr(vs, "enabled", False)),
        }
    except Exception as e:
        checks["vector"] = {"status": "degraded", "error": str(e)[:200]}

    body = {
        "status": "healthy" if ready else "unhealthy",
        "service": "backend",
        "checks": checks,
        "timestamp": datetime.utcnow().isoformat(),
        "version": "2.1.0",
        "environment": s.environment,
        "debug_mode": s.debug,
    }
    if not ready:
        raise HTTPException(status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE, detail=body)
    return body

# Prometheus scrape endpoint (not under /api)
app.include_router(prometheus_router, tags=["observability"])

# Integrations endpoints are served by knowledge_integrations router at /api/integrations
# (list, document-types, index-stats) to ensure real data from DB and Pinecone.

# Global exception handler — never flatten HTTPException to 500
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    request_id = request.headers.get("X-Request-ID") or getattr(
        request.state, "request_id", None
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": f"http_{exc.status_code}",
                "message": exc.detail if isinstance(exc.detail, str) else str(exc.detail),
                "request_id": request_id,
            },
            "detail": exc.detail,
        },
        headers=getattr(exc, "headers", None) or {},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Unhandled exceptions only — HTTPException is handled above."""
    from app.logging_config import get_request_aware_logger

    logger = get_request_aware_logger("api.exceptions")
    request_id = request.headers.get("X-Request-ID") or getattr(
        request.state, "request_id", None
    )

    logger.error(
        "Unhandled Exception",
        {
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "request_method": request.method,
            "request_path": request.url.path,
            "request_id": request_id,
            "stack_trace": traceback.format_exc(),
        },
    )

    is_debug = get_settings().debug
    message = f"Internal server error: {exc}" if is_debug else "Internal server error"
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_error",
                "message": message,
                "request_id": request_id,
            },
            "detail": message,
        },
    )
