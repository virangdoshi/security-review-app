"""
User Management API Routes
Handles API keys, custom knowledge sources, and threat model configurations
"""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import UserTable, get_db
from app.logging_config import get_logger
from app.models import User
from app.routers.auth import get_current_user, require_superuser
from app.rate_limit import limiter
from app.services import user_service
from app.services.api_key_service import ApiKeyService
from app.services.custom_knowledge_service import CustomKnowledgeService
from app.services.llm_service import LLMService
from app.services.threat_modeling_service import (ThreatModel,
                                                  ThreatModelConfig,
                                                  ThreatModelingService)
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

logger = get_logger(__name__)
router = APIRouter()


class AdminCreateUserRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=512)
    name: Optional[str] = Field(default=None, max_length=255)
    is_superuser: bool = False


class AdminUserResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str
    is_superuser: bool
    is_active: bool
    created_at: Optional[datetime] = None
    last_login: Optional[datetime] = None


class AdminSetActiveRequest(BaseModel):
    is_active: bool


class AuditLogResponse(BaseModel):
    id: str
    action: str
    actor_user_id: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    detail: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: Optional[datetime] = None


def _admin_user_response(row: UserTable) -> AdminUserResponse:
    return AdminUserResponse(
        id=row.id,
        email=row.email,
        name=row.name,
        role=row.role,
        is_superuser=bool(row.is_superuser),
        is_active=bool(row.is_active),
        created_at=row.created_at,
        last_login=row.last_login,
    )


@router.get("", response_model=List[AdminUserResponse])
async def list_users(
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
):
    """List all users (superuser only)."""
    rows = db.query(UserTable).order_by(UserTable.created_at.desc()).all()
    return [_admin_user_response(r) for r in rows]


@router.post("", response_model=AdminUserResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
):
    """Create a user account (superuser only)."""
    from app.services.audit_service import record_audit

    try:
        row = user_service.create_user(
            db,
            email=payload.email,
            password=payload.password,
            name=payload.name,
            role="admin" if payload.is_superuser else "user",
            is_superuser=payload.is_superuser,
        )
    except user_service.DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with that email already exists.",
        )
    except (user_service.InvalidPasswordError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    logger.info(
        "Admin %s created user %s (superuser=%s)",
        current_user.email,
        row.email,
        payload.is_superuser,
    )
    record_audit(
        db,
        action="admin.user_create",
        actor_user_id=current_user.id,
        resource_type="user",
        resource_id=row.id,
        detail={"email": row.email, "is_superuser": payload.is_superuser},
        ip=request.client.host if request.client else None,
    )
    return _admin_user_response(row)


@router.patch("/{user_id}/active", response_model=AdminUserResponse)
async def admin_set_user_active(
    user_id: str,
    payload: AdminSetActiveRequest,
    request: Request,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
):
    """Activate or deactivate a user (superuser only)."""
    from app.services.audit_service import record_audit

    if user_id == current_user.id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own account.",
        )

    row = user_service.get_user_by_id(db, user_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    row.is_active = bool(payload.is_active)
    if not row.is_active:
        # Revoke outstanding JWTs
        row.token_version = int(getattr(row, "token_version", 0) or 0) + 1
    db.commit()
    db.refresh(row)

    action = "admin.user_activate" if row.is_active else "admin.user_deactivate"
    record_audit(
        db,
        action=action,
        actor_user_id=current_user.id,
        resource_type="user",
        resource_id=row.id,
        detail={"is_active": row.is_active, "email": row.email},
        ip=request.client.host if request.client else None,
    )
    return _admin_user_response(row)


@router.get("/audit", response_model=List[AuditLogResponse])
async def list_audit_logs(
    limit: int = 50,
    offset: int = 0,
    action: Optional[str] = None,
    current_user: User = Depends(require_superuser),
    db: Session = Depends(get_db),
):
    """Recent audit events (superuser only) — doubles as admin job/activity history."""
    from app.services.audit_service import list_audit

    limit = max(1, min(limit, 200))
    offset = max(0, offset)
    rows = list_audit(db, limit=limit, offset=offset, action=action)
    return [
        AuditLogResponse(
            id=r.id,
            action=r.action,
            actor_user_id=r.actor_user_id,
            resource_type=r.resource_type,
            resource_id=r.resource_id,
            detail=r.detail if isinstance(r.detail, dict) else None,
            ip_address=r.ip_address,
            created_at=r.created_at,
        )
        for r in rows
    ]


# Pydantic models
class ApiKeyCreate(BaseModel):
    provider: str  # openai, anthropic
    api_key: str
    key_name: str

class ApiKeyResponse(BaseModel):
    id: str
    provider: str
    key_name: str
    created_at: datetime
    last_used: Optional[datetime]
    usage_count: int

class KnowledgeSourceCreate(BaseModel):
    name: str
    description: str
    source_type: str
    content: str
    url: Optional[str] = None
    tags: Optional[List[str]] = None
    security_category: Optional[str] = None

class KnowledgeSourceResponse(BaseModel):
    id: str
    name: str
    description: str
    source_type: str
    url: Optional[str]
    tags: List[str]
    security_category: Optional[str]
    created_at: datetime
    updated_at: datetime
    indexed_at: Optional[datetime]
    vector_count: int

class ThreatModelConfigRequest(BaseModel):
    threat_model: str
    enabled: bool
    config: Dict[str, Any]
    weight: float = 1.0

# API Key Management
@router.post("/api-keys", response_model=Dict[str, Any])
@limiter.limit("20/minute")
async def create_api_key(
    request: Request,
    api_key_data: ApiKeyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new API key"""
    try:
        # Optional live validation (OpenAI/Gemini call out). Disable if offline or flaky egress.
        validate_on_save = os.getenv("API_KEY_VALIDATE_ON_SAVE", "true").lower() not in (
            "0",
            "false",
            "no",
        )
        if validate_on_save:
            is_valid = await ApiKeyService.validate_api_key(
                api_key_data.provider,
                api_key_data.api_key,
            )
            if not is_valid:
                raise HTTPException(
                    status_code=400,
                    detail="API key could not be verified. Check the key, network egress to the provider, or set API_KEY_VALIDATE_ON_SAVE=false to store without a live check.",
                )
        
        result = await ApiKeyService.add_api_key(
            user_id=current_user.id,
            provider=api_key_data.provider,
            api_key=api_key_data.api_key,
            key_name=api_key_data.key_name
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Failed to create API key"))
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create API key: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/api-keys", response_model=List[ApiKeyResponse])
async def list_api_keys(
    provider: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all API keys for a user"""
    try:
        keys = await ApiKeyService.get_api_keys(current_user.id, provider)
        return keys
    except Exception as e:
        logger.error(f"Failed to list API keys: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.delete("/api-keys/{key_id}")
async def delete_api_key(
    key_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete an API key"""
    try:
        success = await ApiKeyService.delete_api_key(current_user.id, key_id)
        if not success:
            raise HTTPException(status_code=404, detail="API key not found")
        
        return {"message": "API key deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete API key: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# Custom Knowledge Sources
@router.post("/knowledge-sources", response_model=Dict[str, Any])
async def create_knowledge_source(
    source_data: KnowledgeSourceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new custom knowledge source"""
    try:
        service = CustomKnowledgeService()
        result = await service.add_knowledge_source(
            user_id=current_user.id,
            name=source_data.name,
            description=source_data.description,
            source_type=source_data.source_type,
            content=source_data.content,
            url=source_data.url,
            tags=source_data.tags,
            security_category=source_data.security_category
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Failed to create knowledge source"))
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create knowledge source: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/knowledge-sources", response_model=List[KnowledgeSourceResponse])
async def list_knowledge_sources(
    source_type: Optional[str] = None,
    security_category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List knowledge sources for a user"""
    try:
        service = CustomKnowledgeService()
        sources = await service.get_knowledge_sources(current_user.id, source_type, security_category)
        return sources
    except Exception as e:
        logger.error(f"Failed to list knowledge sources: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/knowledge-sources/{source_id}")
async def get_knowledge_source(
    source_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get a specific knowledge source"""
    try:
        service = CustomKnowledgeService()
        source = await service.get_knowledge_source(current_user.id, source_id)
        
        if not source:
            raise HTTPException(status_code=404, detail="Knowledge source not found")
        
        return source
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get knowledge source: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.put("/knowledge-sources/{source_id}")
async def update_knowledge_source(
    source_id: str,
    updates: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a knowledge source"""
    try:
        service = CustomKnowledgeService()
        success = await service.update_knowledge_source(current_user.id, source_id, updates)
        
        if not success:
            raise HTTPException(status_code=404, detail="Knowledge source not found")
        
        return {"message": "Knowledge source updated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update knowledge source: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.delete("/knowledge-sources/{source_id}")
async def delete_knowledge_source(
    source_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a knowledge source"""
    try:
        service = CustomKnowledgeService()
        success = await service.delete_knowledge_source(current_user.id, source_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Knowledge source not found")
        
        return {"message": "Knowledge source deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete knowledge source: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/knowledge-sources/predefined")
async def get_predefined_sources(
    current_user: User = Depends(get_current_user),
):
    """Get predefined knowledge source templates"""
    try:
        service = CustomKnowledgeService()
        sources = await service.get_predefined_sources()
        return {"sources": sources}
    except Exception as e:
        logger.error(f"Failed to get predefined sources: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/knowledge-sources/search")
async def search_knowledge_sources(
    search_data: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Search across knowledge sources"""
    try:
        query = search_data.get("query", "")
        limit = search_data.get("limit", 10)
        source_type = search_data.get("source_type")
        security_category = search_data.get("security_category")
        
        service = CustomKnowledgeService()
        results = await service.search_knowledge_sources(
            user_id=current_user.id,
            query=query,
            limit=limit,
            source_type=source_type,
            security_category=security_category
        )
        
        return {"results": results}
        
    except Exception as e:
        logger.error(f"Failed to search knowledge sources: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# Threat Model Configuration
@router.get("/threat-models")
async def get_threat_models(
    current_user: User = Depends(get_current_user),
):
    """Get available threat models and their configurations"""
    try:
        service = ThreatModelingService(LLMService())
        enabled_models = service.get_enabled_models()
        
        models = []
        for model in enabled_models:
            config = service.model_configs[model]
            models.append({
                "name": model.value,
                "enabled": config.enabled,
                "weight": config.weight,
                "config": config.config
            })
        
        return {"models": models}
        
    except Exception as e:
        logger.error(f"Failed to get threat models: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/threat-models/{model_name}/config")
async def update_threat_model_config(
    model_name: str,
    config_data: ThreatModelConfigRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update threat model configuration"""
    try:
        # Convert string to enum
        try:
            model_enum = ThreatModel(model_name)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid threat model")
        
        service = ThreatModelingService(LLMService())
        config = ThreatModelConfig(
            model=model_enum,
            enabled=config_data.enabled,
            config=config_data.config,
            weight=config_data.weight
        )
        
        service.update_model_config(model_enum, config)
        
        return {"message": f"Threat model {model_name} configuration updated"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update threat model config: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

# User Settings Integration
@router.post("/llm-keys/update")
async def update_llm_keys(
    keys_data: Dict[str, str],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update LLM API keys for user"""
    try:
        openai_key = keys_data.get("openai")
        anthropic_key = keys_data.get("anthropic")
        
        results = {}
        
        if openai_key:
            result = await ApiKeyService.add_api_key(
                user_id=current_user.id,
                provider="openai",
                api_key=openai_key,
                key_name="Default OpenAI Key"
            )
            results["openai"] = result
        
        if anthropic_key:
            result = await ApiKeyService.add_api_key(
                user_id=current_user.id,
                provider="anthropic",
                api_key=anthropic_key,
                key_name="Default Anthropic Key"
            )
            results["anthropic"] = result
        
        return {"message": "LLM keys updated", "results": results}
        
    except Exception as e:
        logger.error(f"Failed to update LLM keys: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.get("/llm-keys/status")
async def get_llm_keys_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get status of LLM API keys for user"""
    try:
        openai_keys = await ApiKeyService.get_api_keys(current_user.id, "openai")
        anthropic_keys = await ApiKeyService.get_api_keys(current_user.id, "anthropic")
        
        return {
            "openai": {
                "configured": len(openai_keys) > 0,
                "key_count": len(openai_keys),
                "keys": [{"id": k["id"], "key_name": k["key_name"], "last_used": k["last_used"]} for k in openai_keys]
            },
            "anthropic": {
                "configured": len(anthropic_keys) > 0,
                "key_count": len(anthropic_keys),
                "keys": [{"id": k["id"], "key_name": k["key_name"], "last_used": k["last_used"]} for k in anthropic_keys]
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get LLM keys status: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
