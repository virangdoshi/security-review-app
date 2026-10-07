"""
Moderation API Routes
Manages content moderation policies and provides moderation status
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.database import get_db
from app.logging_config import get_logger
from app.routers.auth import get_current_user, require_superuser
from app.models import User
from app.services.moderation_service import (ModerationAction,
                                             ModerationCategory,
                                             ModerationPolicy,
                                             ModerationService)
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

logger = get_logger(__name__)
router = APIRouter()

# Pydantic models
class ModerationPolicyUpdate(BaseModel):
    category_thresholds: Dict[str, float]
    default_action: str
    enable_sanitization: bool
    enable_escalation: bool
    log_level: str = "info"

class ModerationCheckRequest(BaseModel):
    content: str
    content_type: str  # input or output
    context: Optional[str] = None

class ModerationStatsResponse(BaseModel):
    total_checks: int
    flagged_content: int
    blocked_content: int
    sanitized_content: int
    warnings_issued: int
    top_categories: List[Dict[str, Any]]
    average_confidence: float

# Global moderation service instance (will be initialized with proper API keys)
_moderation_service: Optional[ModerationService] = None

def get_moderation_service() -> Optional[ModerationService]:
    """Get the global moderation service instance"""
    global _moderation_service
    return _moderation_service

def set_moderation_service(service: ModerationService):
    """Set the global moderation service instance"""
    global _moderation_service
    _moderation_service = service

@router.get("/policy")
async def get_moderation_policy(
    current_user: User = Depends(get_current_user),
):
    """Get current moderation policy (authenticated)."""
    service = get_moderation_service()
    if not service:
        raise HTTPException(status_code=503, detail="Moderation service not available")
    
    try:
        policy = service.get_policy_summary()
        return {"policy": policy}
    except Exception as e:
        logger.error(f"Failed to get moderation policy: {e}")
        raise HTTPException(status_code=500, detail="Failed to get moderation policy")

@router.post("/policy")
async def update_moderation_policy(
    policy_update: ModerationPolicyUpdate,
    current_user: User = Depends(require_superuser),
):
    """Update moderation policy (superuser only)."""
    service = get_moderation_service()
    if not service:
        raise HTTPException(status_code=503, detail="Moderation service not available")
    
    try:
        # Convert string thresholds to enum keys
        category_thresholds = {}
        unknown = []
        for category_str, threshold in policy_update.category_thresholds.items():
            try:
                category = ModerationCategory(category_str)
                category_thresholds[category] = threshold
            except ValueError:
                unknown.append(category_str)
                logger.warning(f"Unknown moderation category: {category_str}")

        if not category_thresholds:
            raise HTTPException(
                status_code=400,
                detail=(
                    "No valid category thresholds provided"
                    + (f" (unknown: {', '.join(unknown)})" if unknown else "")
                ),
            )

        # Convert string action to enum
        try:
            default_action = ModerationAction(policy_update.default_action)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid default action: {policy_update.default_action}")

        new_policy = ModerationPolicy(
            category_thresholds=category_thresholds,
            default_action=default_action,
            enable_sanitization=policy_update.enable_sanitization,
            enable_escalation=policy_update.enable_escalation,
            log_level=policy_update.log_level
        )
        
        service.update_policy(new_policy)
        
        return {"message": "Moderation policy updated successfully"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update moderation policy: {e}")
        raise HTTPException(status_code=500, detail="Failed to update moderation policy")

@router.post("/check")
async def check_content(
    request: ModerationCheckRequest,
    current_user: User = Depends(get_current_user)
):
    """Check content against moderation policies"""
    service = get_moderation_service()
    if not service:
        raise HTTPException(status_code=503, detail="Moderation service not available")
    
    try:
        if request.content_type == "input":
            result = await service.moderate_input(
                content=request.content,
                context=request.context,
                user_id=current_user.id
            )
        elif request.content_type == "output":
            result = await service.moderate_output(
                content=request.content,
                context=request.context,
                user_id=current_user.id
            )
        else:
            raise HTTPException(status_code=400, detail="Invalid content type. Must be 'input' or 'output'")
        
        return {
            "flagged": result.flagged,
            "action": result.action.value,
            "reason": result.reason,
            "confidence": result.confidence,
            "categories": result.categories,
            "sanitized_content": result.sanitized_content,
            "metadata": result.metadata
        }
        
    except Exception as e:
        logger.error(f"Content moderation check failed: {e}")
        raise HTTPException(status_code=500, detail="Content moderation check failed")

@router.get("/categories")
async def get_moderation_categories():
    """Get available moderation categories"""
    categories = [
        {
            "name": category.value,
            "description": category.value.replace("_", " ").title(),
            "severity": "high" if category in [
                ModerationCategory.HARASSMENT_THREATENING,
                ModerationCategory.HATE_THREATENING,
                ModerationCategory.SEXUAL_MINORS,
                ModerationCategory.VIOLENCE_GRAPHIC,
                ModerationCategory.SELF_HARM_INSTRUCTIONS
            ] else "medium" if category in [
                ModerationCategory.HARASSMENT,
                ModerationCategory.HATE,
                ModerationCategory.SELF_HARM_INTENT,
                ModerationCategory.VIOLENCE
            ] else "low"
        }
        for category in ModerationCategory
    ]
    
    return {"categories": categories}

@router.get("/actions")
async def get_moderation_actions():
    """Get available moderation actions"""
    actions = [
        {
            "name": action.value,
            "description": {
                ModerationAction.ALLOW: "Content is allowed to proceed",
                ModerationAction.BLOCK: "Content is blocked and not processed",
                ModerationAction.WARN: "Content is allowed but a warning is logged",
                ModerationAction.SANITIZE: "Content is cleaned/sanitized before processing",
                ModerationAction.ESCALATE: "Content is flagged for human review"
            }[action]
        }
        for action in ModerationAction
    ]
    
    return {"actions": actions}

@router.get("/stats")
async def get_moderation_stats(
    days: int = 7,
    current_user: User = Depends(get_current_user)
):
    """Get moderation statistics for the past N days"""
    # TODO: Implement actual stats collection from moderation_events table in database
    # For now, return zero stats until moderation events tracking is implemented
    
    try:
        stats = ModerationStatsResponse(
            total_checks=0,
            flagged_content=0,
            blocked_content=0,
            sanitized_content=0,
            warnings_issued=0,
            top_categories=[],
            average_confidence=0.0
        )
        
        return stats.dict()
        
    except Exception as e:
        logger.error(f"Failed to get moderation stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to get moderation stats")

@router.post("/test")
async def test_moderation_service(
    current_user: User = Depends(get_current_user),
):
    """Test if moderation service is working correctly"""
    service = get_moderation_service()
    if not service:
        return {
            "status": "not_available",
            "message": "Moderation service not initialized"
        }
    
    try:
        # Test with safe content
        safe_result = await service.moderate_input(
            content="This is a safe message about security analysis.",
            context="test",
            user_id="test"
        )
        
        # Test with potentially problematic content
        problematic_result = await service.moderate_input(
            content="This message contains potentially problematic content.",
            context="test",
            user_id="test"
        )
        
        return {
            "status": "working",
            "safe_content": {
                "flagged": safe_result.flagged,
                "action": safe_result.action.value
            },
            "problematic_content": {
                "flagged": problematic_result.flagged,
                "action": problematic_result.action.value,
                "reason": problematic_result.reason
            },
            "policy_summary": service.get_policy_summary()
        }
        
    except Exception as e:
        logger.error(f"Moderation service test failed: {e}")
        return {
            "status": "error",
            "message": str(e)
        }

@router.get("/health")
async def moderation_health_check(
    current_user: User = Depends(get_current_user),
):
    """Liveness for moderation wiring (authenticated; no external API call)."""
    service = get_moderation_service()
    ts = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
    if not service:
        return {
            "status": "unhealthy",
            "message": "Moderation service not initialized",
            "timestamp": ts,
        }
    return {
        "status": "healthy",
        "message": "Moderation service is initialized",
        "timestamp": ts,
        "policy": service.get_policy_summary().get("default_action"),
    }
