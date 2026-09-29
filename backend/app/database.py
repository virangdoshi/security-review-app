import base64
import json
import os
import threading
import time
import traceback
import weakref
import atexit
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Dict, Optional, Set

from starlette.exceptions import HTTPException

from app.logging_config import get_request_aware_logger
from cryptography.fernet import Fernet, MultiFernet
from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, Integer,
                        String, Text, UniqueConstraint, create_engine, event, inspect, text)
from sqlalchemy.orm import declarative_base, sessionmaker, Session as SQLAlchemySession
from sqlalchemy.pool import Pool

from app.config import get_settings

logger = get_request_aware_logger(__name__)

# Enhanced session tracking with proper lifecycle management and leak prevention
_active_sessions: Dict[int, Dict] = {}
_active_connections: Dict[int, Dict] = {}  # Track actual DB connections
_sessions_lock = threading.RLock()  # Use RLock for better thread safety
_connection_pool_stats = {
    "total_created": 0,
    "total_closed": 0,
    "peak_active": 0,
    "leaks_detected": 0,
    "forced_cleanups": 0
}

# Session cleanup monitoring
_session_cleanup_interval = 300  # 5 minutes
_last_cleanup_time = time.time()
_max_session_lifetime = 3600  # 1 hour max session lifetime

# Weak reference tracking for garbage collection
_session_weak_refs: Set[weakref.ref] = set()
_connection_weak_refs: Set[weakref.ref] = set()

def get_active_sessions_count():
    """Get count of active database sessions (for debugging)"""
    with _sessions_lock:
        return len(_active_sessions)

def get_session_stats():
    """Get detailed session statistics"""
    with _sessions_lock:
        return {
            "active_sessions": len(_active_sessions),
            "session_details": list(_active_sessions.values()),
            "pool_stats": _connection_pool_stats.copy()
        }

def register_session(session_id: int, session_info: Dict):
    """Register a new session for tracking with enhanced monitoring"""
    with _sessions_lock:
        # Check for existing session (potential leak)
        if session_id in _active_sessions:
            logger.warning("Session ID collision detected - potential leak", {
                "session_id": session_id,
                "existing_thread": _active_sessions[session_id].get("thread_id"),
                "current_thread": threading.get_ident()
            })
            # Force cleanup of existing session
            _force_cleanup_session(session_id)
        
        _active_sessions[session_id] = {
            "session_id": session_id,
            "created_at": datetime.utcnow(),
            "thread_id": threading.get_ident(),
            "last_activity": datetime.utcnow(),
            "state": "active",
            **session_info
        }
        _connection_pool_stats["total_created"] += 1
        current_active = len(_active_sessions)
        if current_active > _connection_pool_stats["peak_active"]:
            _connection_pool_stats["peak_active"] = current_active
        
        # Add weak reference for garbage collection monitoring
        if "session_object" in session_info:
            weak_ref = weakref.ref(session_info["session_object"], 
                                 lambda ref: _session_gc_callback(session_id))
            _session_weak_refs.add(weak_ref)
        
        logger.debug("Database session registered", {
            "session_id": session_id,
            "active_count": current_active
        })
        
        # Periodic cleanup check
        _check_and_cleanup_old_sessions()

def unregister_session(session_id: int, closed_properly: bool = True):
    """Unregister a session from tracking with enhanced cleanup"""
    with _sessions_lock:
        if session_id in _active_sessions:
            session_info = _active_sessions.pop(session_id)
            session_duration = (datetime.utcnow() - session_info["created_at"]).total_seconds()
            
            # Clean up weak references
            _cleanup_weak_refs(session_id)
            
            if not closed_properly:
                _connection_pool_stats["leaks_detected"] += 1
                logger.warning("Database session leak detected", {
                    "session_id": session_id,
                    "duration_seconds": session_duration,
                    "thread_id": session_info.get("thread_id")
                })
                # Attempt forced cleanup
                _force_cleanup_session(session_id)
            else:
                _connection_pool_stats["total_closed"] += 1
                logger.debug("Database session closed properly", {
                    "session_id": session_id
                })
        else:
            logger.warning("Attempted to unregister unknown session", {
                "session_id": session_id
            })

@contextmanager
def managed_session(session_factory):
    """Enhanced context manager for automatic session lifecycle management with leak prevention"""
    session = None
    session_id = None
    connection_id = None
    
    try:
        session = session_factory()
        session_id = id(session)
        
        # Track the actual database connection
        if hasattr(session, 'connection'):
            try:
                conn = session.connection()
                connection_id = id(conn)
                register_connection(connection_id, {
                    "session_id": session_id,
                    "created_at": datetime.utcnow()
                })
            except Exception as e:
                logger.debug("Could not track connection", {"error": str(e)})
        
        register_session(session_id, {
            "factory": str(session_factory),
            "state": "created",
            "session_object": session  # Store for weak reference tracking
        })
        
        yield session
        
        # Update last activity time
        with _sessions_lock:
            if session_id in _active_sessions:
                _active_sessions[session_id]["last_activity"] = datetime.utcnow()
        
    except Exception as e:
        if session:
            # Auth / validation responses are not database failures; avoid ERROR noise in logs.
            if isinstance(e, HTTPException):
                logger.debug(
                    "Database session context ended with HTTPException",
                    {
                        "session_id": session_id,
                        "status_code": e.status_code,
                        "detail": getattr(e, "detail", None),
                    },
                )
            else:
                logger.error(
                    "Database session error",
                    {
                        "session_id": session_id,
                        "error": str(e),
                        "error_type": type(e).__name__,
                    },
                )
            try:
                session.rollback()
                logger.debug("Database session rolled back after error", {
                    "session_id": session_id
                })
            except Exception as rollback_error:
                logger.error("Failed to rollback database session", {
                    "session_id": session_id,
                    "rollback_error": str(rollback_error)
                })
        raise
    finally:
        if session:
            try:
                # Ensure proper cleanup
                if session.is_active:
                    session.rollback()  # Ensure no pending transactions
                session.close()
                
                # Clean up connection tracking
                if connection_id:
                    unregister_connection(connection_id)
                
                unregister_session(session_id, closed_properly=True)
                
            except Exception as close_error:
                logger.error("Error closing database session", {
                    "session_id": session_id,
                    "close_error": str(close_error)
                })
                unregister_session(session_id, closed_properly=False)
                
                # Force cleanup
                if connection_id:
                    unregister_connection(connection_id)

# Database connection event listeners
def log_connection_connect(dbapi_connection, connection_record):
    """Log new database connections - reduced verbosity"""
    logger.debug("Database connection established", {
        "connection_id": id(dbapi_connection),
        "pool_size": connection_record.pool.size() if hasattr(connection_record, 'pool') else 'unknown'
    })

def log_connection_checkout(dbapi_connection, connection_record, connection_proxy):
    """Log connection checkout - reduced verbosity"""
    # Only log on checkout issues or high pool usage
    pool = connection_record.pool
    if hasattr(pool, 'checkedout') and hasattr(pool, 'size'):
        if pool.checkedout() > pool.size() * 0.8:  # Log only when pool is getting full
            logger.debug("Database connection checkout (high pool usage)", {
                "connection_id": id(dbapi_connection),
                "checked_out": pool.checkedout(),
                "pool_size": pool.size()
            })

def log_connection_checkin(dbapi_connection, connection_record):
    """Log connection checkin - reduced verbosity"""
    # Minimal logging for checkin events
    pass  # Disabled to reduce noise

def log_connection_invalidate(dbapi_connection, connection_record, exception):
    """Log connection invalidation - keep this as it's important"""
    logger.warning("Database connection invalidated", {
        "connection_id": id(dbapi_connection),
        "exception": str(exception) if exception else None,
        "exception_type": type(exception).__name__ if exception else None
    })

_settings = get_settings()
DATABASE_URL = _settings.database_url or os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable must be set")

# Create engine with connection logging
# MySQL: no sslmode. PostgreSQL (legacy): disable SSL for local proxy.
_connect_args = {}
if DATABASE_URL and "127.0.0.1" in DATABASE_URL and "postgresql" in DATABASE_URL:
    _connect_args = {"sslmode": "disable"}
# pool_pre_ping recovers from dropped idle connections (DB restart / proxy).
# pool_recycle bounds max connection age for long-lived Postgres sessions.
_engine_kwargs = {
    "connect_args": _connect_args,
    "pool_pre_ping": True,
}
if DATABASE_URL and not str(DATABASE_URL).startswith("sqlite"):
    _engine_kwargs["pool_recycle"] = 1800
engine = create_engine(DATABASE_URL, **_engine_kwargs)

# Register event listeners for connection pool
if hasattr(engine.pool, 'add_listener'):
    engine.pool.add_listener(Pool)
    event.listen(engine.pool, 'connect', log_connection_connect)
    event.listen(engine.pool, 'checkout', log_connection_checkout)
    event.listen(engine.pool, 'checkin', log_connection_checkin)
    event.listen(engine.pool, 'invalidate', log_connection_invalidate)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class DocumentTable(Base):
    __tablename__ = "documents"
    
    id = Column(String(36), primary_key=True)
    filename = Column(String(255), nullable=False)
    document_type = Column(String(64), nullable=False)
    content = Column(Text)
    file_path = Column(String(1024))
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    size_bytes = Column(Integer)
    status = Column(String(64), default="uploaded")
    source_url = Column(String(2048))  # KB link (Confluence, Notion, etc.)
    # Owner of the document (JWT sub / users.id). Nullable for legacy rows.
    user_id = Column(String(36), nullable=True, index=True)

class AnalysisTable(Base):
    __tablename__ = "analyses"
    
    id = Column(String(36), primary_key=True)
    document_id = Column(String(36), nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    status = Column(String(64), default="pending")  # pending, in_progress, completed, failed
    components = Column(JSON)
    threats = Column(JSON)
    findings = Column(JSON)
    detailed_risks = Column(JSON)  # Added for detailed risk analysis
    gap_analysis = Column(JSON)
    summary = Column(JSON)  # Changed from Text to JSON for structured summary
    confidence_score = Column(Float)
    analysis_metadata = Column(JSON)  # Added for analysis metadata
    raw_llm_output = Column(Text)  # Raw LLM analysis output for debugging/transparency
    
    # Performance tracking fields
    started_at = Column(DateTime)  # When analysis started
    completed_at = Column(DateTime)  # When analysis completed
    duration_seconds = Column(Float)  # Total duration in seconds
    processing_duration_seconds = Column(Float)  # Core processing duration (excluding setup)
    setup_duration_seconds = Column(Float)  # Initial setup duration
    # Owner of the analysis (JWT sub / users.id). Nullable for legacy rows.
    user_id = Column(String(36), nullable=True, index=True)

class KnowledgeSourceTable(Base):
    __tablename__ = "knowledge_sources"
    
    id = Column(String(36), primary_key=True)
    name = Column(String(255), nullable=False)
    type = Column(String(64), nullable=False)
    url = Column(String(2048))
    source_type = Column(String(64), nullable=False)
    last_updated = Column(DateTime, default=datetime.utcnow)
    status = Column(String(64), default="active")

class ChatSessionTable(Base):
    __tablename__ = "chat_sessions"
    
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_activity = Column(DateTime, default=datetime.utcnow)
    analysis_context = Column(JSON)

class ChatMessageTable(Base):
    __tablename__ = "chat_messages"
    
    id = Column(String(36), primary_key=True)
    session_id = Column(String(36), nullable=False)
    role = Column(String(64), nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow)
    analysis_context = Column(JSON)

class FeedbackTable(Base):
    __tablename__ = "feedback"
    
    id = Column(String(36), primary_key=True)
    finding_id = Column(String(36), nullable=False)
    session_id = Column(String(36), nullable=False)
    feedback_type = Column(String(64), nullable=False)
    comment = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)

class UserTable(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    role = Column(String(64), nullable=False)
    # password_hash is nullable to allow future SSO-only users; local-password
    # authentication requires a non-empty hash (see services.user_service).
    password_hash = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    # Bumped on password change to revoke outstanding JWTs (claim ``tv``).
    token_version = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_login = Column(DateTime)


class AuditLogTable(Base):
    """Append-only audit trail for auth, admin, and sensitive mutations."""

    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True)
    action = Column(String(128), nullable=False, index=True)
    actor_user_id = Column(String(36), index=True)
    resource_type = Column(String(64))
    resource_id = Column(String(128), index=True)
    detail = Column(JSON)
    ip_address = Column(String(64))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class IntegrationCredentialsTable(Base):
    __tablename__ = "integration_credentials"
    
    id = Column(String(36), primary_key=True)
    integration_name = Column(String(255), nullable=False)
    integration_type = Column(String(64), nullable=False)  # confluence, notion
    encrypted_credentials = Column(Text, nullable=False)  # Encrypted JSON credentials
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_tested = Column(DateTime)
    connection_status = Column(String(64), default="unknown")  # connected, failed, unknown
    test_results = Column(JSON)  # Store last test results

class UserIntegrationCredentialsTable(Base):
    """Per-user encrypted credentials for knowledge integrations (Confluence, Notion)."""

    __tablename__ = "user_integration_credentials"
    __table_args__ = (
        UniqueConstraint("user_id", "integration_slug", name="uq_user_integration_slug"),
    )

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    integration_slug = Column(String(64), nullable=False)
    integration_type = Column(String(64), nullable=False)
    encrypted_credentials = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_tested = Column(DateTime)
    connection_status = Column(String(64), default="unknown")
    test_results = Column(JSON)

class IntegrationStateTable(Base):
    __tablename__ = "integration_states"
    
    integration_name = Column(String(255), primary_key=True)
    integration_type = Column(String(64), nullable=False)
    is_active = Column(Boolean, default=True)
    last_connected = Column(DateTime)
    document_count = Column(Integer, default=0)
    last_sync = Column(DateTime)
    sync_status = Column(String(64), default="pending")  # pending, in_progress, completed, failed
    sync_error = Column(Text)  # Last sync error message
    integration_metadata = Column(JSON)  # Additional integration metadata

class DocumentIndexTable(Base):
    __tablename__ = "document_indices"
    
    id = Column(String(36), primary_key=True)
    integration_name = Column(String(255), nullable=False)
    source_document_id = Column(String(255), nullable=False)  # Original document ID from integration
    title = Column(String(512), nullable=False)
    content_hash = Column(String(64))  # Hash of content for change detection
    indexed_at = Column(DateTime, default=datetime.utcnow)
    last_updated = Column(DateTime, default=datetime.utcnow)
    vector_id = Column(String(256))  # Pinecone vector ID
    document_metadata = Column(JSON)  # Document metadata (type, tags, etc.)
    is_active = Column(Boolean, default=True)

class UserSettingsTable(Base):
    __tablename__ = "user_settings"
    
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    setting_key = Column(String(255), nullable=False)
    setting_value = Column(String(4096), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class UserApiKeysTable(Base):
    __tablename__ = "user_api_keys"
    
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    provider = Column(String(64), nullable=False)  # openai, anthropic
    encrypted_api_key = Column(Text, nullable=False)
    key_name = Column(String(255), nullable=False)  # User-friendly name for the key
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_used = Column(DateTime)
    usage_count = Column(Integer, default=0)

class CustomKnowledgeSourceTable(Base):
    __tablename__ = "custom_knowledge_sources"
    
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    source_type = Column(String(64), nullable=False)  # owasp_top10, asvs, custom, etc.
    content = Column(Text, nullable=False)  # The actual knowledge content
    url = Column(String(2048))  # Optional URL for online sources
    tags = Column(JSON)  # Tags for categorization
    security_category = Column(String(128))  # authentication, authorization, etc.
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    indexed_at = Column(DateTime)  # When it was last indexed in vector DB
    vector_ids = Column(JSON)  # List of vector IDs in Pinecone

class ThreatModelConfigTable(Base):
    __tablename__ = "threat_model_configs"
    
    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), nullable=False)
    threat_model = Column(String(64), nullable=False)  # stride, pasta, custom
    is_enabled = Column(Boolean, default=True)
    config = Column(JSON)  # Model-specific configuration
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SystemSettingsTable(Base):
    __tablename__ = "system_settings"
    
    setting_key = Column(String(255), primary_key=True)
    setting_value = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Encryption utilities
class CredentialManager:
    def __init__(self):
        keys = self._load_keys()
        if len(keys) == 1:
            self.cipher: Fernet | MultiFernet = Fernet(keys[0])
        else:
            self.cipher = MultiFernet([Fernet(k) for k in keys])
        self.key = keys[0]

    def _load_keys(self) -> list[bytes]:
        """Load Fernet key(s): settings → GCP → file → generate.

        FERNET_KEY_PREVIOUS enables MultiFernet rotation without re-encrypting
        all rows immediately (decrypt accepts previous; encrypt uses current).
        """
        settings = get_settings()
        keys: list[bytes] = []

        if settings.fernet_key:
            keys.append(settings.fernet_key.encode() if isinstance(settings.fernet_key, str) else settings.fernet_key)
        if settings.fernet_key_previous:
            prev = (
                settings.fernet_key_previous.encode()
                if isinstance(settings.fernet_key_previous, str)
                else settings.fernet_key_previous
            )
            if prev not in keys:
                keys.append(prev)

        if keys:
            return keys

        # GCP Secret Manager
        secret_project = settings.gcp_encryption_key_project or os.getenv(
            "GCP_ENCRYPTION_KEY_PROJECT"
        )
        secret_name = settings.gcp_encryption_key_secret or os.getenv(
            "GCP_ENCRYPTION_KEY_SECRET"
        )
        if secret_project and secret_name:
            try:
                from google.cloud import secretmanager

                client = secretmanager.SecretManagerServiceClient()
                secret_path = (
                    f"projects/{secret_project}/secrets/{secret_name}/versions/latest"
                )
                response = client.access_secret_version(name=secret_path)
                return [response.payload.data]
            except Exception as e:
                logger.error(
                    "Failed to load encryption key from Google Secret Manager, "
                    "falling back to local key file",
                    {"error": str(e), "project": secret_project, "secret": secret_name},
                )

        key_file = "encryption.key"
        if os.path.exists(key_file):
            with open(key_file, "rb") as f:
                return [f.read()]

        if settings.is_production_like:
            raise RuntimeError(
                "FERNET_KEY must be set in production-like environments "
                "(file-generated keys are not allowed)."
            )

        key = Fernet.generate_key()
        with open(key_file, "wb") as f:
            f.write(key)
        logger.warning("Generated new local encryption.key — set FERNET_KEY for shared deploys")
        return [key]

    def encrypt_credentials(self, credentials: dict) -> str:
        """Encrypt credentials dictionary"""
        credentials_json = json.dumps(credentials)
        encrypted = self.cipher.encrypt(credentials_json.encode())
        return base64.b64encode(encrypted).decode()

    def decrypt_credentials(self, encrypted_credentials: str) -> dict:
        """Decrypt credentials string"""
        encrypted = base64.b64decode(encrypted_credentials.encode())
        decrypted = self.cipher.decrypt(encrypted)
        return json.loads(decrypted.decode())

# Global credential manager
credential_manager = CredentialManager()

def _dialect_type(column: str, dialect_name: str) -> str:
    """Return the correct DDL type per dialect for ad-hoc ALTERs (dev bridge only)."""
    is_postgres = dialect_name == "postgresql"
    if column.endswith("_at"):
        return "TIMESTAMP" if is_postgres else "DATETIME"
    if column == "password_hash":
        return "VARCHAR(255)"
    if column == "user_id":
        return "VARCHAR(36)"
    if column == "token_version":
        return "INTEGER" if is_postgres else "INTEGER"
    if column in ("is_active", "is_superuser"):
        return "BOOLEAN" if is_postgres else "TINYINT(1)"
    return "DOUBLE PRECISION" if is_postgres else "DOUBLE"


async def init_db():
    """Create tables. Legacy ALTER bridge runs only outside production-like env.

    Production/staging must use ``alembic upgrade head`` (docker-entrypoint).
    Set APPLY_LEGACY_SCHEMA_ALTERS=false to disable ALTERs in development too.
    """
    Base.metadata.create_all(bind=engine)

    settings = get_settings()
    if not settings.should_apply_legacy_alters:
        logger.info(
            "Skipping legacy init_db ALTER TABLE bridge "
            "(use Alembic migrations; ENVIRONMENT=%s)",
            settings.environment,
        )
        return

    inspector = inspect(engine)
    dialect_name = engine.dialect.name

    def _ensure_columns(table: str, columns: list[str]) -> None:
        if table not in inspector.get_table_names():
            return
        existing = {col["name"] for col in inspector.get_columns(table)}
        for column in columns:
            if column in existing:
                continue
            col_type = _dialect_type(column, dialect_name)
            quoted = f'"{column}"' if dialect_name == "postgresql" else f"`{column}`"
            with engine.connect() as conn:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {quoted} {col_type}"))
                conn.commit()
                logger.info("Added %s column to %s table (legacy bridge)", column, table)

    _ensure_columns(
        "analyses",
        [
            "raw_llm_output",
            "started_at",
            "completed_at",
            "duration_seconds",
            "processing_duration_seconds",
            "setup_duration_seconds",
            "user_id",
        ],
    )
    with engine.connect() as conn:
        conn.execute(
            text("UPDATE analyses SET raw_llm_output = '' WHERE raw_llm_output IS NULL")
        )
        conn.commit()

    _ensure_columns("users", ["password_hash", "is_active", "is_superuser", "token_version"])
    with engine.connect() as conn:
        conn.execute(text("UPDATE users SET is_active = TRUE WHERE is_active IS NULL"))
        conn.execute(
            text("UPDATE users SET is_superuser = FALSE WHERE is_superuser IS NULL")
        )
        conn.execute(
            text("UPDATE users SET token_version = 0 WHERE token_version IS NULL")
        )
        conn.commit()

    _ensure_columns("documents", ["user_id"])

def get_db():
    """Enhanced database dependency with automatic leak prevention and monitoring"""
    with managed_session(SessionLocal) as db:
        yield db


@contextmanager
def session_scope():
    """Short-lived session for service code outside FastAPI DI.

    Prefer this over ``next(get_db())``, which abandons the managed_session
    generator and can leak pool checkouts until GC.
    """
    with managed_session(SessionLocal) as db:
        yield db

# Additional helper functions for enhanced session management
def register_connection(connection_id: int, connection_info: Dict):
    """Track actual database connections"""
    with _sessions_lock:
        _active_connections[connection_id] = {
            "connection_id": connection_id,
            "created_at": datetime.utcnow(),
            **connection_info
        }

def unregister_connection(connection_id: int):
    """Remove connection from tracking"""
    with _sessions_lock:
        if connection_id in _active_connections:
            del _active_connections[connection_id]

def _session_gc_callback(session_id: int):
    """Callback when session is garbage collected"""
    with _sessions_lock:
        # Only attempt cleanup if session is still tracked (wasn't properly closed)
        if session_id in _active_sessions:
            logger.warning("Session garbage collected without proper cleanup", {
                "session_id": session_id
            })
            unregister_session(session_id, closed_properly=False)
        # Clean up weak reference regardless
        _cleanup_weak_refs(session_id)

def _cleanup_weak_refs(session_id: int):
    """Clean up weak references for a session"""
    refs_to_remove = []
    for ref in _session_weak_refs:
        if ref() is None:  # Object was garbage collected
            refs_to_remove.append(ref)
    
    for ref in refs_to_remove:
        _session_weak_refs.discard(ref)

def _force_cleanup_session(session_id: int):
    """Force cleanup of a leaked session"""
    with _sessions_lock:
        if session_id in _active_sessions:
            session_info = _active_sessions[session_id]
            try:
                # Try to get the session object and close it
                if "session_object" in session_info:
                    session_obj = session_info["session_object"]
                    if hasattr(session_obj, 'close') and not session_obj.closed:
                        session_obj.close()
                        logger.info("Force closed leaked session", {
                            "session_id": session_id
                        })
            except Exception as e:
                logger.error("Failed to force cleanup session", {
                    "session_id": session_id,
                    "error": str(e)
                })
            finally:
                _connection_pool_stats["forced_cleanups"] += 1

def _check_and_cleanup_old_sessions():
    """Check for and clean up old sessions"""
    global _last_cleanup_time
    
    current_time = time.time()
    if current_time - _last_cleanup_time < _session_cleanup_interval:
        return
    
    _last_cleanup_time = current_time
    
    with _sessions_lock:
        current_time = datetime.utcnow()
        sessions_to_remove = []
        
        for session_id, session_info in _active_sessions.items():
            age = (current_time - session_info["created_at"]).total_seconds()
            if age > _max_session_lifetime:
                sessions_to_remove.append(session_id)
        
        for session_id in sessions_to_remove:
            logger.warning("Cleaning up old session", {
                "session_id": session_id,
                "age_seconds": age
            })
            _force_cleanup_session(session_id)
            unregister_session(session_id, closed_properly=False)

def get_connection_pool_stats():
    """Get comprehensive connection pool statistics"""
    with _sessions_lock:
        return {
            "active_sessions": len(_active_sessions),
            "active_connections": len(_active_connections),
            "pool_stats": _connection_pool_stats.copy(),
            "weak_refs_count": len(_session_weak_refs)
        }

def get_db_status():
    """Get database connection status for health checks"""
    try:
        # Test database connection
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        return {
            "status": "healthy",
            "connection_pool": get_connection_pool_stats(),
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error("Database health check failed", {"error": str(e)})
        return {
            "status": "unhealthy",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }

# Register cleanup on application exit
def _cleanup_all_sessions():
    """Cleanup all sessions on application exit (avoid logging here: streams may be closed)."""
    try:
        with _sessions_lock:
            for session_id in list(_active_sessions.keys()):
                _force_cleanup_session(session_id)
                unregister_session(session_id, closed_properly=False)
    except Exception:
        pass

# Register exit handler
atexit.register(_cleanup_all_sessions)
