"""Central application settings (Pydantic Settings)."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

EnvironmentName = Literal[
    "development", "dev", "local", "test", "staging", "production", "prod"
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=False, alias="DEBUG")
    secret_key: str = Field(default="", alias="SECRET_KEY")
    algorithm: str = Field(default="HS256", alias="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")
    access_cookie_name: str = Field(default="access_token", alias="ACCESS_COOKIE_NAME")
    jwt_issuer: str = Field(default="security-review-app", alias="JWT_ISSUER")
    jwt_audience: str = Field(default="security-review-app", alias="JWT_AUDIENCE")

    database_url: str = Field(
        default="sqlite:///./security_review.db", alias="DATABASE_URL"
    )
    fernet_key: str = Field(default="", alias="FERNET_KEY")
    fernet_key_previous: str = Field(default="", alias="FERNET_KEY_PREVIOUS")
    gcp_encryption_key_project: str = Field(default="", alias="GCP_ENCRYPTION_KEY_PROJECT")
    gcp_encryption_key_secret: str = Field(default="", alias="GCP_ENCRYPTION_KEY_SECRET")

    allow_self_registration: bool = Field(
        default=False, alias="ALLOW_SELF_REGISTRATION"
    )
    allowed_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="ALLOWED_ORIGINS",
    )
    allowed_hosts: str = Field(
        default="localhost,127.0.0.1", alias="ALLOWED_HOSTS"
    )
    trusted_host_allow_all: bool = Field(
        default=False, alias="TRUSTED_HOST_ALLOW_ALL"
    )
    enable_hsts: bool = Field(default=False, alias="ENABLE_HSTS")
    # Bearer token required for GET /metrics in production-like environments.
    # Leave empty in local/dev (endpoint stays open). Set a long random value in prod.
    metrics_token: str = Field(default="", alias="METRICS_TOKEN")
    skip_startup_indexing: bool = Field(
        default=False, alias="SKIP_STARTUP_INDEXING"
    )
    # Explicit, development-only SQL fallback for demos and offline development.
    # It never substitutes for Pinecone in production-like environments.
    enable_local_document_fallback: bool = Field(
        default=False, alias="ENABLE_LOCAL_DOCUMENT_FALLBACK"
    )
    # When false (default in production-like), skip ad-hoc ALTER TABLE in init_db.
    apply_legacy_schema_alters: bool = Field(
        default=True, alias="APPLY_LEGACY_SCHEMA_ALTERS"
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_to_file: bool = Field(default=False, alias="LOG_TO_FILE")
    log_file_path: str = Field(default="backend.log", alias="LOG_FILE_PATH")

    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    enable_refresh_tokens: bool = Field(default=False, alias="ENABLE_REFRESH_TOKENS")
    refresh_token_expire_days: int = Field(default=14, alias="REFRESH_TOKEN_EXPIRE_DAYS")
    refresh_cookie_name: str = Field(default="refresh_token", alias="REFRESH_COOKIE_NAME")
    enable_otel: bool = Field(default=False, alias="ENABLE_OTEL")
    otel_service_name: str = Field(
        default="security-review-api", alias="OTEL_SERVICE_NAME"
    )
    otel_exporter_otlp_endpoint: str = Field(
        default="", alias="OTEL_EXPORTER_OTLP_ENDPOINT"
    )
    upload_dir: str = Field(default="./uploads", alias="UPLOAD_DIR")
    max_file_size: int = Field(default=10_485_760, alias="MAX_FILE_SIZE")
    enable_virus_scan: bool = Field(default=False, alias="ENABLE_VIRUS_SCAN")
    http_connect_timeout: float = Field(default=5.0, alias="HTTP_CONNECT_TIMEOUT")
    http_read_timeout: float = Field(default=60.0, alias="HTTP_READ_TIMEOUT")
    http_max_retries: int = Field(default=3, alias="HTTP_MAX_RETRIES")

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    pinecone_api_key: str = Field(default="", alias="PINECONE_API_KEY")
    pinecone_environment: str = Field(default="", alias="PINECONE_ENVIRONMENT")
    default_llm_provider: str = Field(default="openai", alias="DEFAULT_LLM_PROVIDER")

    # OpenAI-compatible local LLM (Ollama, LM Studio, etc.)
    local_llm_base_url: str = Field(
        default="http://127.0.0.1:11434/v1", alias="LOCAL_LLM_BASE_URL"
    )
    local_llm_model: str = Field(default="", alias="LOCAL_LLM_MODEL")
    local_llm_api_key: str = Field(default="ollama", alias="LOCAL_LLM_API_KEY")
    # Hybrid security review asks for large JSON; 14B+ local models often need
    # well over 5 minutes. Keep listing/test probes on shorter callers.
    local_llm_timeout_seconds: float = Field(
        default=900.0, alias="LOCAL_LLM_TIMEOUT_SECONDS"
    )

    @field_validator("max_file_size", mode="before")
    @classmethod
    def _parse_size(cls, v):
        if isinstance(v, int):
            return v
        if v is None or v == "":
            return 10_485_760
        s = str(v).strip().upper().replace(" ", "")
        # Support legacy values like "50MB" / "10mb" / bare integers
        multipliers = {"KB": 1024, "MB": 1024**2, "GB": 1024**3, "B": 1}
        for suffix, mult in multipliers.items():
            if s.endswith(suffix):
                return int(float(s[: -len(suffix)]) * mult)
        return int(s)

    @field_validator(
        "debug",
        "allow_self_registration",
        "trusted_host_allow_all",
        "enable_hsts",
        "skip_startup_indexing",
        "enable_local_document_fallback",
        "log_to_file",
        "apply_legacy_schema_alters",
        "enable_virus_scan",
        "enable_refresh_tokens",
        "enable_otel",
        mode="before",
    )
    @classmethod
    def _parse_bool(cls, v):
        if isinstance(v, bool):
            return v
        if v is None:
            return False
        return str(v).lower() in ("1", "true", "yes", "on")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def host_list(self) -> list[str]:
        hosts = [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]
        if self.trusted_host_allow_all:
            return hosts + ["*"]
        if not self.is_production_like:
            return hosts + ["*"]
        return hosts

    @property
    def is_production_like(self) -> bool:
        return self.environment.lower() in ("production", "prod", "staging")

    @property
    def docs_enabled(self) -> bool:
        return self.debug and not self.is_production_like

    @property
    def should_apply_legacy_alters(self) -> bool:
        if self.is_production_like:
            return False
        return self.apply_legacy_schema_alters


@lru_cache
def get_settings() -> Settings:
    return Settings()


def environment() -> str:
    return get_settings().environment.lower()


def is_production_like() -> bool:
    return get_settings().is_production_like


def trusted_host_list() -> list[str]:
    return get_settings().host_list


def validate_production_settings() -> None:
    """Fail fast on insecure settings when ENVIRONMENT is production-like."""
    s = get_settings()
    if not s.is_production_like:
        return
    if s.debug:
        raise RuntimeError(
            "DEBUG must be false when ENVIRONMENT is production, prod, or staging."
        )
    if s.enable_virus_scan:
        raise RuntimeError(
            "ENABLE_VIRUS_SCAN=true is not production-ready (stub always passes). "
            "Leave it false until a real scanner is wired in virus_scan_hook."
        )
    if s.enable_local_document_fallback:
        raise RuntimeError(
            "ENABLE_LOCAL_DOCUMENT_FALLBACK is development-only and must be false "
            "when ENVIRONMENT is production, prod, or staging."
        )
    if len(s.secret_key) < 32:
        raise RuntimeError(
            "SECRET_KEY must be set and at least 32 characters when "
            "ENVIRONMENT is production, prod, or staging."
        )
    if not s.fernet_key:
        raise RuntimeError(
            "FERNET_KEY must be set when ENVIRONMENT is production-like."
        )
    try:
        from cryptography.fernet import Fernet

        key = s.fernet_key.encode() if isinstance(s.fernet_key, str) else s.fernet_key
        Fernet(key)
    except Exception as exc:
        raise RuntimeError(
            "FERNET_KEY must be a valid url-safe base64-encoded 32-byte key."
        ) from exc
    db_url = (s.database_url or "").lower()
    if db_url.startswith("sqlite"):
        raise RuntimeError(
            "DATABASE_URL must not use sqlite in production-like environments."
        )
    if "*" in s.cors_origins and s.is_production_like:
        raise RuntimeError(
            "ALLOWED_ORIGINS must not include '*' with credentials in production-like env."
        )
    if s.enable_refresh_tokens:
        try:
            import redis

            client = redis.from_url(
                s.redis_url, socket_connect_timeout=2, decode_responses=True
            )
            client.ping()
        except Exception as exc:
            raise RuntimeError(
                "ENABLE_REFRESH_TOKENS is set but Redis is unreachable "
                f"({s.redis_url}). Fix Redis or disable refresh tokens."
            ) from exc
