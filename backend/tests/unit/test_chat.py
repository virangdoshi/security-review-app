"""Unit tests for chat request/response validation."""

from datetime import datetime

import pytest
from app.routers.chat import ChatRequest, ChatResponse


class TestChatModels:
    def test_chat_request_validation_success(self):
        request = ChatRequest(
            message="Hello, how can you help me?",
            analysis_context={"components": [], "threats": []},
            chat_history=[{"role": "user", "content": "Previous message"}],
        )

        assert request.message == "Hello, how can you help me?"
        assert len(request.chat_history) == 1

    def test_chat_request_empty_message(self):
        with pytest.raises(ValueError, match="Message cannot be empty"):
            ChatRequest(message="")

        with pytest.raises(ValueError, match="Message cannot be empty"):
            ChatRequest(message="   ")

    def test_chat_request_message_too_long(self):
        with pytest.raises(ValueError, match="Message too long"):
            ChatRequest(message="a" * 10001)

    def test_chat_request_unsafe_content(self):
        for unsafe_msg in (
            "<script>alert('xss')</script>",
            "javascript:alert('xss')",
        ):
            with pytest.raises(ValueError, match="potentially unsafe content"):
                ChatRequest(message=unsafe_msg)

    def test_chat_request_chat_history_too_large(self):
        large_history = [{"role": "user", "content": f"Message {i}"} for i in range(51)]
        with pytest.raises(ValueError, match="Chat history too large"):
            ChatRequest(message="Hello", chat_history=large_history)

    def test_chat_request_sanitization(self):
        request = ChatRequest(message="   Hello world   ")
        assert request.message == "Hello world"

    def test_chat_response_structure(self):
        timestamp = datetime.utcnow()
        response = ChatResponse(
            response="I can help you with security analysis!",
            timestamp=timestamp,
        )
        assert response.response.startswith("I can help")
