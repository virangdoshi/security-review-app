import uuid
from datetime import datetime
from typing import Optional, List

from app.database import get_db, UserSettingsTable
from app.models import User
from app.routers.auth import get_current_user, get_current_user_optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.services.llm_service import LLMService
from app.services.local_llm import (
    SETTING_API_KEY,
    SETTING_BASE_URL,
    SETTING_MODEL,
    list_local_models,
    resolve_local_llm_config,
    validate_local_llm_base_url,
)

router = APIRouter()

# Pydantic models
class SettingBase(BaseModel):
    setting_key: str
    setting_value: str

class SettingCreate(SettingBase):
    user_id: Optional[str] = "default"  # Default user for now

class SettingUpdate(BaseModel):
    setting_value: str

class SettingResponse(SettingBase):
    id: str
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class DarkModeResponse(BaseModel):
    dark_mode: bool
    timestamp: str

class DarkModeRequest(BaseModel):
    dark_mode: bool

class LLMProviderStatus(BaseModel):
    provider: str
    name: str
    available: bool
    status: str
    model: Optional[str] = None
    error: Optional[str] = None

class LLMProvidersResponse(BaseModel):
    providers: List[LLMProviderStatus]
    current_provider: str
    timestamp: str


class SetLlmProviderRequest(BaseModel):
    provider: str


class LocalLlmConfigResponse(BaseModel):
    base_url: str
    model: str
    api_key_set: bool
    configured: bool


class LocalLlmConfigUpdate(BaseModel):
    base_url: str = Field(..., min_length=1)
    model: str = Field(..., min_length=1)
    api_key: Optional[str] = None


class LocalLlmModelItem(BaseModel):
    id: str
    name: str


class LocalLlmModelsResponse(BaseModel):
    models: List[LocalLlmModelItem]
    error: Optional[str] = None


class LocalLlmTestResponse(BaseModel):
    model_config = {"protected_namespaces": ()}

    ok: bool
    model_count: int
    error: Optional[str] = None


# Helper functions
def get_setting(db: Session, user_id: str, setting_key: str) -> Optional[UserSettingsTable]:
    """Get a specific setting for a user"""
    return db.query(UserSettingsTable).filter(
        UserSettingsTable.user_id == user_id,
        UserSettingsTable.setting_key == setting_key
    ).first()

def upsert_setting(db: Session, user_id: str, setting_key: str, setting_value: str) -> UserSettingsTable:
    """Insert or update a setting"""
    existing = get_setting(db, user_id, setting_key)
    
    if existing:
        existing.setting_value = setting_value
        existing.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing
    else:
        new_setting = UserSettingsTable(
            id=str(uuid.uuid4()),
            user_id=user_id,
            setting_key=setting_key,
            setting_value=setting_value
        )
        db.add(new_setting)
        db.commit()
        db.refresh(new_setting)
        return new_setting


def _user_local_llm_overrides(db: Session, user_id: str) -> dict:
    base = get_setting(db, user_id, SETTING_BASE_URL)
    model = get_setting(db, user_id, SETTING_MODEL)
    key = get_setting(db, user_id, SETTING_API_KEY)
    return {
        "user_base_url": base.setting_value if base else None,
        "user_model": model.setting_value if model else None,
        "user_api_key": key.setting_value if key else None,
    }


def load_local_llm_config_for_user(db: Session, user_id: str) -> dict:
    return resolve_local_llm_config(**_user_local_llm_overrides(db, user_id))


# Endpoints
@router.get("/dark-mode", response_model=DarkModeResponse)
async def get_dark_mode(
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Get the current dark mode setting"""
    if current_user:
        setting = get_setting(db, current_user.id, "dark_mode")
        
        # Default to true (dark mode) if no setting exists
        dark_mode_value = True
        if setting:
            dark_mode_value = setting.setting_value.lower() == "true"
    else:
        # For non-authenticated users, default to true (dark mode)
        dark_mode_value = True
    
    return {
        "dark_mode": dark_mode_value,
        "timestamp": datetime.utcnow().isoformat()
    }

@router.post("/dark-mode", response_model=DarkModeResponse)
async def set_dark_mode(
    request: DarkModeRequest, 
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """Set the dark mode setting"""
    if current_user:
        upsert_setting(db, current_user.id, "dark_mode", str(request.dark_mode))
    
    return {
        "dark_mode": request.dark_mode,
        "timestamp": datetime.utcnow().isoformat()
    }

@router.get("/providers/status", response_model=LLMProvidersResponse)
async def get_llm_providers_status_nested(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get status of all LLM providers and current selection (nested path)"""
    return await get_llm_providers_status(db=db, current_user=current_user)

@router.get("/providers", response_model=LLMProvidersResponse)  
async def get_llm_providers_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get status of all LLM providers and current selection"""
    try:
        local_cfg = load_local_llm_config_for_user(db, current_user.id)
        llm_service = LLMService(
            local_base_url=local_cfg["base_url"] or None,
            local_model=local_cfg["model"] or None,
            local_api_key=local_cfg["api_key"] or None,
        )
        
        # Get current provider setting (default to first available provider)
        current_setting = get_setting(db, current_user.id, "llm_provider")
        current_provider = current_setting.setting_value if current_setting else None
        
        providers = []
        
        # Check OpenAI status
        if llm_service.openai_client:
            providers.append({
                "provider": "openai",
                "name": "OpenAI",
                "available": True,
                "status": "Connected",
                "model": getattr(llm_service, "default_model", None) or "gpt-5.4",
                "error": None
            })
        else:
            providers.append({
                "provider": "openai",
                "name": "OpenAI",
                "available": False,
                "status": "Not configured",
                "model": None,
                "error": "API key not found"
            })
        
        # Check Anthropic status
        if llm_service.anthropic_client:
            providers.append({
                "provider": "anthropic",
                "name": "Anthropic Claude",
                "available": True,
                "status": "Connected",
                "model": "claude-3-sonnet-20240620",
                "error": None
            })
        else:
            providers.append({
                "provider": "anthropic",
                "name": "Anthropic Claude",
                "available": False,
                "status": "Not configured",
                "model": None,
                "error": "API key not found"
            })
        
        # Check Gemini status
        if llm_service.gemini_client:
            providers.append({
                "provider": "gemini",
                "name": "Google Gemini",
                "available": True,
                "status": "Connected",
                "model": "gemini-3-pro-preview",
                "error": None
            })
        else:
            providers.append({
                "provider": "gemini",
                "name": "Google Gemini",
                "available": False,
                "status": "Not configured",
                "model": None,
                "error": "API key not found"
            })

        # Local / Ollama (configured = base URL + model saved or env)
        if local_cfg["configured"] and llm_service.local_client:
            providers.append({
                "provider": "local",
                "name": "Local (Ollama)",
                "available": True,
                "status": "Configured",
                "model": local_cfg["model"],
                "error": None
            })
        else:
            providers.append({
                "provider": "local",
                "name": "Local (Ollama)",
                "available": False,
                "status": "Not configured",
                "model": local_cfg.get("model") or None,
                "error": "Set base URL and select a model in Local LLM settings"
            })
        
        # Ensure current_provider is set to a valid available provider
        if not current_provider or not any(p["provider"] == current_provider for p in providers):
            # Find first available provider, default to "openai" if none available
            available_providers = [p["provider"] for p in providers if p["available"]]
            current_provider = available_providers[0] if available_providers else "openai"
        
        return {
            "providers": providers,
            "current_provider": current_provider,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get provider status: {str(e)}")

@router.post("/provider")
async def set_llm_provider(
    body: SetLlmProviderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Set the default LLM provider; JSON body must include `provider`."""
    provider = body.provider
    try:
        valid_providers = ["openai", "anthropic", "gemini", "local"]
        if provider not in valid_providers:
            raise HTTPException(status_code=400, detail=f"Invalid provider. Must be one of: {valid_providers}")
        
        local_cfg = load_local_llm_config_for_user(db, current_user.id)
        llm_service = LLMService(
            local_base_url=local_cfg["base_url"] or None,
            local_model=local_cfg["model"] or None,
            local_api_key=local_cfg["api_key"] or None,
        )
        provider_available = False
        
        if provider == "openai" and llm_service.openai_client:
            provider_available = True
        elif provider == "anthropic" and llm_service.anthropic_client:
            provider_available = True
        elif provider == "gemini" and llm_service.gemini_client:
            provider_available = True
        elif provider == "local" and local_cfg["configured"] and llm_service.local_client:
            provider_available = True
        
        if not provider_available:
            raise HTTPException(status_code=400, detail=f"Provider '{provider}' is not available or not configured")
        
        # Save the setting
        upsert_setting(db, current_user.id, "llm_provider", provider)
        
        return {
            "provider": provider,
            "status": "success",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to set provider: {str(e)}")


@router.get("/local-llm", response_model=LocalLlmConfigResponse)
async def get_local_llm_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = load_local_llm_config_for_user(db, current_user.id)
    key_row = get_setting(db, current_user.id, SETTING_API_KEY)
    return {
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "api_key_set": bool(key_row and key_row.setting_value),
        "configured": bool(cfg["configured"]),
    }


@router.put("/local-llm", response_model=LocalLlmConfigResponse)
async def put_local_llm_config(
    body: LocalLlmConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        base_url = validate_local_llm_base_url(body.base_url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    model = body.model.strip()
    if not model:
        raise HTTPException(status_code=400, detail="Model is required")

    overrides = _user_local_llm_overrides(db, current_user.id)
    api_key = (body.api_key if body.api_key is not None else overrides.get("user_api_key")) or "ollama"

    models, list_err = await list_local_models(base_url, api_key=api_key)
    if models:
        ids = {m["id"] for m in models}
        if model not in ids:
            raise HTTPException(
                status_code=400,
                detail=f"Model '{model}' is not available on the local server. Refresh the model list.",
            )
    # If unreachable, allow keeping/saving model so URL-only edits work offline
    elif list_err:
        prev = overrides.get("user_model")
        if prev and prev != model:
            # Changing model while offline — reject
            raise HTTPException(
                status_code=400,
                detail=f"Cannot verify model while local LLM is unreachable: {list_err}",
            )

    upsert_setting(db, current_user.id, SETTING_BASE_URL, base_url)
    upsert_setting(db, current_user.id, SETTING_MODEL, model)
    if body.api_key is not None:
        if body.api_key.strip():
            upsert_setting(db, current_user.id, SETTING_API_KEY, body.api_key.strip())
        else:
            existing = get_setting(db, current_user.id, SETTING_API_KEY)
            if existing:
                db.delete(existing)
                db.commit()

    cfg = load_local_llm_config_for_user(db, current_user.id)
    key_row = get_setting(db, current_user.id, SETTING_API_KEY)
    return {
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "api_key_set": bool(key_row and key_row.setting_value),
        "configured": bool(cfg["configured"]),
    }


@router.get("/local-llm/models", response_model=LocalLlmModelsResponse)
async def get_local_llm_models(
    base_url: Optional[str] = Query(None, description="Override base URL before save"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = load_local_llm_config_for_user(db, current_user.id)
    url = (base_url or cfg["base_url"] or "").strip()
    if not url:
        return {"models": [], "error": "Base URL is required"}
    try:
        url = validate_local_llm_base_url(url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    models, err = await list_local_models(url, api_key=cfg["api_key"])
    return {"models": models, "error": err}


@router.post("/local-llm/test", response_model=LocalLlmTestResponse)
async def test_local_llm(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = load_local_llm_config_for_user(db, current_user.id)
    if not cfg["base_url"]:
        return {"ok": False, "model_count": 0, "error": "Base URL is not configured"}
    try:
        validate_local_llm_base_url(cfg["base_url"])
    except ValueError as e:
        return {"ok": False, "model_count": 0, "error": str(e)}
    models, err = await list_local_models(cfg["base_url"], api_key=cfg["api_key"])
    return {
        "ok": bool(models) and not err,
        "model_count": len(models),
        "error": err if not models else None,
    }


@router.get("/", response_model=list[SettingResponse])
async def list_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all settings for the current user"""
    settings = db.query(UserSettingsTable).filter(
        UserSettingsTable.user_id == current_user.id
    ).all()
    
    return settings


# Register static paths before /{setting_key} or paths like /provider match the param route.
@router.get("/{setting_key}", response_model=Optional[SettingResponse])
async def get_setting_endpoint(
    setting_key: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get a specific setting by key"""
    setting = get_setting(db, current_user.id, setting_key)

    if not setting:
        return None

    return setting


@router.post("/{setting_key}", response_model=SettingResponse)
async def set_setting_endpoint(
    setting_key: str,
    setting_value: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Set a specific setting by key"""
    setting = upsert_setting(db, current_user.id, setting_key, setting_value)

    return setting
