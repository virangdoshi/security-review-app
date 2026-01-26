"""
Unit tests for chat service
"""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.routers.chat import ChatRequest, ChatResponse
from fastapi import HTTPException


class TestChatRouter:
    """Test chat router endpoints and validation"""
    
    def test_chat_request_validation_success(self):
        """Test valid chat request"""
        request = ChatRequest(
            message="Hello, how can you help me?",
            analysis_context={"components": [], "threats": []},
            chat_history=[{"role": "user", "content": "Previous message"}]
        )
        
        assert request.message == "Hello, how can you help me?"
        assert request.analysis_context == {"components": [], "threats": []}
        assert len(request.chat_history) == 1
    
    def test_chat_request_empty_message(self):
        """Test chat request with empty message"""
        with pytest.raises(ValueError, match="Message cannot be empty"):
            ChatRequest(message="")
        
        with pytest.raises(ValueError, match="Message cannot be empty"):
            ChatRequest(message="   ")
        
        with pytest.raises(ValueError, match="Message cannot be empty"):
            ChatRequest(message=None)
    
    def test_chat_request_message_too_long(self):
        """Test chat request with message too long"""
        long_message = "a" * 10001  # Over 10k character limit
        with pytest.raises(ValueError, match="Message too long"):
            ChatRequest(message=long_message)
    
    def test_chat_request_unsafe_content(self):
        """Test chat request with potentially unsafe content"""
        unsafe_messages = [
            "<script>alert('xss')</script>",
            "javascript:alert('xss')",
            "Check out this <script>malicious code</script>",
            "Visit javascript:void(0) for more info"
        ]
        
        for unsafe_msg in unsafe_messages:
            with pytest.raises(ValueError, match="potentially unsafe content"):
                ChatRequest(message=unsafe_msg)
    
    def test_chat_request_chat_history_too_large(self):
        """Test chat request with too many history messages"""
        large_history = [{"role": "user", "content": f"Message {i}"} for i in range(51)]
        with pytest.raises(ValueError, match="Chat history too large"):
            ChatRequest(message="Hello", chat_history=large_history)
    
    def test_chat_request_sanitization(self):
        """Test message sanitization"""
        request = ChatRequest(message="   Hello world   ")
        assert request.message == "Hello world"  # Should be stripped
        
        request = ChatRequest(message="Hello <b>world</b>")
        assert request.message == "Hello <b>world</b>"  # HTML tags allowed in this context
    
    def test_chat_response_structure(self):
        """Test chat response structure"""
        timestamp = datetime.utcnow()
        response = ChatResponse(
            response="I can help you with security analysis!",
            timestamp=timestamp
        )
        
        assert response.response == "I can help you with security analysis!"
        assert response.timestamp == timestamp
    
    def test_chat_response_edge_cases(self):
        """Test chat response edge cases"""
        # Empty response
        empty_response = ChatResponse(response="", timestamp=datetime.utcnow())
        assert empty_response.response == ""
        
        # Very long response
        long_response = ChatResponse(
            response="This is a very long response " * 100,
            timestamp=datetime.utcnow()
        )
        assert len(long_response.response) > 1000
        
        # Response with special characters
        special_response = ChatResponse(
            response="Response with émojis 🚀 and spëcial chars!",
            timestamp=datetime.utcnow()
        )
        assert "🚀" in special_response.response
        assert "é" in special_response.response
    
    @pytest.mark.asyncio
    async def test_chat_with_assistant_success(self):
        """Test successful chat interaction"""
        request = ChatRequest(
            message="What are the main security risks?",
            analysis_context={"framework": "OWASP"},
            chat_history=[]
        )
        
        # Mock LLM service
        mock_llm_service = AsyncMock()
        mock_llm_service.chat_with_context.return_value = "The main security risks include..."
        
        with patch('app.routers.chat.LLMService', return_value=mock_llm_service):
            from app.routers.chat import chat_with_assistant

            # Mock database dependency
            mock_db = MagicMock()
            
            response = await chat_with_assistant(request, mock_db)
            
            assert isinstance(response, ChatResponse)
            assert response.response == "The main security risks include..."
            assert isinstance(response.timestamp, datetime)
    
    @pytest.mark.asyncio
    async def test_chat_with_assistant_llm_service_error(self):
        """Test chat with LLM service initialization error"""
        request = ChatRequest(message="Hello")
        
        # Mock LLM service to raise initialization error
        with patch('app.routers.chat.LLMService', side_effect=Exception("Service unavailable")):
            from app.routers.chat import chat_with_assistant
            
            mock_db = MagicMock()
            
            with pytest.raises(HTTPException) as exc_info:
                await chat_with_assistant(request, mock_db)
            
            assert exc_info.value.status_code == 503
            assert "AI service temporarily unavailable" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_chat_with_assistant_llm_generation_error(self):
        """Test chat with LLM generation error"""
        request = ChatRequest(message="Hello")
        
        # Mock LLM service to raise generation error
        mock_llm_service = AsyncMock()
        mock_llm_service.chat_with_context.side_effect = Exception("Generation failed")
        
        with patch('app.routers.chat.LLMService', return_value=mock_llm_service):
            from app.routers.chat import chat_with_assistant
            
            mock_db = MagicMock()
            
            with pytest.raises(HTTPException) as exc_info:
                await chat_with_assistant(request, mock_db)
            
            assert exc_info.value.status_code == 503
            assert "Failed to generate AI response" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_chat_with_assistant_empty_response(self):
        """Test chat with empty LLM response"""
        request = ChatRequest(message="Hello")
        
        # Mock LLM service to return empty response
        mock_llm_service = AsyncMock()
        mock_llm_service.chat_with_context.return_value = ""
        
        with patch('app.routers.chat.LLMService', return_value=mock_llm_service):
            from app.routers.chat import chat_with_assistant
            
            mock_db = MagicMock()
            
            with pytest.raises(HTTPException) as exc_info:
                await chat_with_assistant(request, mock_db)
            
            assert exc_info.value.status_code == 500
            assert "empty response from AI service" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_chat_with_assistant_validation_error(self):
        """Test chat with validation error"""
        # Create invalid request
        request = MagicMock()
        request.message = ""  # Empty message
        
        from app.routers.chat import chat_with_assistant
        
        mock_db = MagicMock()
        
        with pytest.raises(HTTPException) as exc_info:
            await chat_with_assistant(request, mock_db)
        
        assert exc_info.value.status_code == 400
    
    @pytest.mark.asyncio
    async def test_get_chat_messages_success(self):
        """Test successful chat messages retrieval"""
        session_id = "session123"
        
        # Mock database query
        mock_messages = [
            MagicMock(
                id="msg1",
                session_id=session_id,
                role="user",
                content="Hello",
                timestamp=datetime.utcnow(),
                analysis_context=None
            ),
            MagicMock(
                id="msg2",
                session_id=session_id,
                role="assistant",
                content="Hi there!",
                timestamp=datetime.utcnow(),
                analysis_context=None
            )
        ]
        
        mock_query = MagicMock()
        mock_query.filter.return_value.order_by.return_value.offset.return_value.limit.return_value.all.return_value = mock_messages
        
        mock_db = MagicMock()
        mock_db.query.return_value = mock_query
        
        with patch('app.routers.chat.ChatMessageTable'):
            from app.routers.chat import get_chat_messages
            
            response = await get_chat_messages(session_id, 50, 0, mock_db)
            
            assert len(response) == 2
            assert response[0].role == "user"
            assert response[1].role == "assistant"
    
    @pytest.mark.asyncio
    async def test_get_chat_messages_validation(self):
        """Test chat messages validation"""
        from app.routers.chat import get_chat_messages
        
        mock_db = MagicMock()
        
        # Test invalid session_id
        with pytest.raises(HTTPException) as exc_info:
            await get_chat_messages("", 50, 0, mock_db)
        assert exc_info.value.status_code == 400
        
        with pytest.raises(HTTPException) as exc_info:
            await get_chat_messages("   ", 50, 0, mock_db)
        assert exc_info.value.status_code == 400
        
        # Test invalid limit
        with pytest.raises(HTTPException) as exc_info:
            await get_chat_messages("session123", 0, 0, mock_db)
        assert exc_info.value.status_code == 400
        
        with pytest.raises(HTTPException) as exc_info:
            await get_chat_messages("session123", 101, 0, mock_db)
        assert exc_info.value.status_code == 400
        
        # Test invalid offset
        with pytest.raises(HTTPException) as exc_info:
            await get_chat_messages("session123", 50, -1, mock_db)
        assert exc_info.value.status_code == 400
    
    @pytest.mark.asyncio
    async def test_get_chat_messages_database_error(self):
        """Test chat messages with database error"""
        session_id = "session123"
        
        mock_db = MagicMock()
        mock_db.query.side_effect = Exception("Database connection failed")
        
        with patch('app.routers.chat.ChatMessageTable'):
            from app.routers.chat import get_chat_messages
            
            with pytest.raises(HTTPException) as exc_info:
                await get_chat_messages(session_id, 50, 0, mock_db)
            
            assert exc_info.value.status_code == 500
            assert "Failed to retrieve chat messages" in str(exc_info.value.detail)
