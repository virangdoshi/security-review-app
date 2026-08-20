import uuid
from datetime import datetime
from typing import Optional, List
from app.database import get_db, UserSettingsTable
from app.models import User
from app.routers.auth import get_current_user, get_current_user_optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.services.llm_service import LLMService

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
        # Initialize LLM service to check provider status
        llm_service = LLMService()
        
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
                "model": "gpt-4o",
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
    """Set the default LLM provider; JSON body must include `provider` (openai, anthropic, or gemini)."""
    provider = body.provider
    try:
        # Validate provider
        valid_providers = ["openai", "anthropic", "gemini"]
        if provider not in valid_providers:
            raise HTTPException(status_code=400, detail=f"Invalid provider. Must be one of: {valid_providers}")
        
        # Check if provider is available
        llm_service = LLMService()
        provider_available = False
        
        if provider == "openai" and llm_service.openai_client:
            provider_available = True
        elif provider == "anthropic" and llm_service.anthropic_client:
            provider_available = True
        elif provider == "gemini" and llm_service.gemini_client:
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
