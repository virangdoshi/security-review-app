import logging
from datetime import datetime
from typing import List, Optional

from app.database import get_db
from app.models import ChatMessage, User
from app.routers.auth import get_current_user
from app.rate_limit import limiter
from app.services.llm_service import LLMService
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, field_validator

router = APIRouter()
logger = logging.getLogger(__name__)

class ChatRequest(BaseModel):
    message: str
    analysis_context: Optional[dict] = None
    chat_history: Optional[List[dict]] = None
    
    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        if v is None or not str(v).strip():
            raise ValueError("Message cannot be empty")
        if len(v) > 10000:  # 10k character limit
            raise ValueError("Message too long (max 10000 characters)")
        # Basic sanitization - remove potential script tags
        if "<script" in v.lower() or "javascript:" in v.lower():
            raise ValueError("Message contains potentially unsafe content")
        return v.strip()
    
    @field_validator("chat_history")
    @classmethod
    def validate_chat_history(cls, v):
        if v is not None and len(v) > 50:  # Limit history size
            raise ValueError("Chat history too large (max 50 messages)")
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
            from app.services.local_llm import apply_user_llm_settings

            apply_user_llm_settings(llm_service, db, current_user.id)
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
        
        from app.database import ChatMessageTable, ChatSessionTable

        session = (
            db.query(ChatSessionTable)
            .filter(ChatSessionTable.id == session_id)
            .first()
        )
        if session is None:
            raise HTTPException(status_code=404, detail="Chat session not found")
        owner_id = str(getattr(session, "user_id", "") or "")
        if owner_id != str(current_user.id) and not getattr(
            current_user, "is_superuser", False
        ):
            raise HTTPException(status_code=404, detail="Chat session not found")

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
