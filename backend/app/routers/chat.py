import logging
from datetime import datetime
from typing import List, Optional

from app.database import get_db, UserSettingsTable
from app.models import ChatMessage, User
from app.routers.auth import get_current_user
from app.rate_limit import limiter
from app.services.llm_service import LLMService
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, validator

router = APIRouter()
logger = logging.getLogger(__name__)

class ChatRequest(BaseModel):
    message: str
    analysis_context: Optional[dict] = None
    chat_history: Optional[List[dict]] = None
    
    @validator('message')
    def validate_message(cls, v):
        if not v or not v.strip():
            raise ValueError('Message cannot be empty')
        if len(v) > 10000:  # 10k character limit
            raise ValueError('Message too long (max 10000 characters)')
        # Basic sanitization - remove potential script tags
        if '<script' in v.lower() or 'javascript:' in v.lower():
            raise ValueError('Message contains potentially unsafe content')
        return v.strip()
    
    @validator('chat_history')
    def validate_chat_history(cls, v):
        if v is not None and len(v) > 50:  # Limit history size
            raise ValueError('Chat history too large (max 50 messages)')
        return v

class ChatResponse(BaseModel):
    response: str
    timestamp: datetime

@router.post("", response_model=ChatResponse)
@limiter.limit("30/minute")
async def chat_with_assistant(
    request: Request,
    chat_request: ChatRequest,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Chat with the security assistant
    """
    try:
        # Additional validation
        if not chat_request.message or len(chat_request.message.strip()) == 0:
            raise HTTPException(status_code=400, detail="Message cannot be empty")
        
        # Initialize LLM service with error handling
        try:
            llm_service = LLMService()
        except Exception as e:
            logger.error(f"Failed to initialize LLM service: {e}")
            raise HTTPException(
                status_code=503, 
                detail="AI service temporarily unavailable"
            )
        # Apply user's saved LLM provider from settings (parity with analysis)
        try:
            setting = db.query(UserSettingsTable).filter(
                UserSettingsTable.user_id == "default",
                UserSettingsTable.setting_key == "llm_provider"
            ).first()
            if setting and setting.setting_value:
                chosen = setting.setting_value.strip().lower()
                if chosen in ("openai", "anthropic", "gemini"):
                    has_client = (
                        (chosen == "openai" and llm_service.openai_client) or
                        (chosen == "anthropic" and llm_service.anthropic_client) or
                        (chosen == "gemini" and llm_service.gemini_client)
                    )
                    if has_client:
                        llm_service.default_provider = chosen
        except Exception as e:
            logger.debug(f"Could not apply llm_provider from settings: {e}")
        
        # Generate response using LLM service with full context
        try:
            response = await llm_service.generate_chat_response(
                message=chat_request.message,
                analysis_context=chat_request.analysis_context,
                chat_history=chat_request.chat_history
            )
        except Exception as e:
            logger.error(f"LLM service error: {e}")
            raise HTTPException(
                status_code=503,
                detail="Failed to generate AI response. Please try again later."
            )
        
        # Validate response
        if not response or len(response.strip()) == 0:
            raise HTTPException(
                status_code=500,
                detail="Received empty response from AI service"
            )
        
        return ChatResponse(
            response=response,
            timestamp=datetime.utcnow()
        )
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error in chat endpoint")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred. Please try again."
        )

@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessage])
@limiter.limit("60/minute")
async def get_chat_messages(
    request: Request,
    session_id: str,
    limit: int = 50,
    offset: int = 0,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Get chat messages for a session with pagination
    """
    try:
        # Validate session_id
        if not session_id or len(session_id.strip()) == 0:
            raise HTTPException(status_code=400, detail="session_id is required")
        
        # Validate pagination parameters
        if limit < 1 or limit > 100:
            raise HTTPException(status_code=400, detail="limit must be between 1 and 100")
        
        if offset < 0:
            raise HTTPException(status_code=400, detail="offset must be non-negative")
        
        # Query messages with pagination
        from app.database import ChatMessageTable
        messages = db.query(ChatMessageTable).filter(
            ChatMessageTable.session_id == session_id
        ).order_by(
            ChatMessageTable.timestamp.desc()
        ).offset(offset).limit(limit).all()
        
        # Convert to response format
        result = []
        for msg in messages:
            result.append(ChatMessage(
                id=msg.id,
                session_id=msg.session_id,
                role=msg.role,
                content=msg.content,
                timestamp=msg.timestamp,
                analysis_context=msg.analysis_context
            ))
        
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error retrieving chat messages for session {session_id}")
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve chat messages"
        )
