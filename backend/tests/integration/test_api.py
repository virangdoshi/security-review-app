"""
Integration tests for API endpoints
"""

import uuid
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.database import Base, ChatMessageTable, DocumentTable, get_db
# Import the main application
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class TestAPIIntegration:
    """Integration tests for API endpoints"""
    
    @pytest.fixture(scope="function")
    def test_db(self):
        """Create test database"""
        engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(engine)
        
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        yield db
        
        db.close()
    
    @pytest.fixture(scope="function")
    def test_client(self, test_db):
        """Create test client with test database"""
        def override_get_db():
            try:
                yield test_db
            finally:
                pass
        
        app.dependency_overrides[get_db] = override_get_db
        
        with TestClient(app) as client:
            yield client
        
        app.dependency_overrides.clear()
    
    @pytest.fixture
    def sample_document(self, test_db):
        """Create sample document for testing"""
        doc = DocumentTable(
            id=str(uuid.uuid4()),
            filename="test_document.pdf",
            document_type="pdf",
            content="This is a test document content for security analysis.",
            file_path="/uploads/test_document.pdf",
            size_bytes=1024,
            status="uploaded"
        )
        test_db.add(doc)
        test_db.commit()
        return doc
    
    def test_health_check(self, test_client):
        """Test health check endpoint"""
        response = test_client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "version" in data
        assert "environment" in data
    
    def test_authentication_login(self, test_client):
        """Test authentication login endpoint"""
        response = test_client.post("/api/auth/login", json={"user_id": "test_user"})
        
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "expires_in" in data
    
    def test_authentication_me(self, test_client):
        """Test getting current user info"""
        # First login to get token
        login_response = test_client.post("/api/auth/login", json={"user_id": "test_user"})
        token = login_response.json()["access_token"]
        
        # Use token to get user info
        headers = {"Authorization": f"Bearer {token}"}
        response = test_client.get("/api/auth/me", headers=headers)
        
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert "email" in data
        assert "name" in data
        assert "role" in data
    
    def test_authentication_invalid_token(self, test_client):
        """Test authentication with invalid token"""
        headers = {"Authorization": "Bearer invalid_token"}
        response = test_client.get("/api/auth/me", headers=headers)
        
        assert response.status_code == 401
    
    def test_analysis_start(self, test_client, sample_document):
        """Test starting document analysis"""
        request_data = {
            "document_id": sample_document.id,
            "analysis_type": "security",
            "options": {"framework": "OWASP"}
        }
        
        response = test_client.post("/api/analysis/analyze", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "analysis_id" in data
        assert data["document_id"] == sample_document.id
        assert data["document_title"] == sample_document.filename
        assert data["status"] == "started" or "confidence_score" in data
    
    def test_analysis_invalid_document_id(self, test_client):
        """Test analysis with invalid document ID"""
        request_data = {
            "document_id": "invalid_doc_id",
            "analysis_type": "security"
        }
        
        response = test_client.post("/api/analysis/analyze", json=request_data)
        
        assert response.status_code == 404
    
    def test_analysis_invalid_analysis_type(self, test_client, sample_document):
        """Test analysis with invalid analysis type"""
        request_data = {
            "document_id": sample_document.id,
            "analysis_type": "invalid_type"
        }
        
        response = test_client.post("/api/analysis/analyze", json=request_data)
        
        assert response.status_code == 400
    
    def test_analysis_get_result(self, test_client, sample_document):
        """Test getting analysis result"""
        # First start analysis
        request_data = {
            "document_id": sample_document.id,
            "analysis_type": "security"
        }
        
        start_response = test_client.post("/api/analysis/analyze", json=request_data)
        analysis_id = start_response.json()["analysis_id"]
        
        # Get analysis result
        response = test_client.get(f"/api/analysis/analyze/{analysis_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["analysis_id"] == analysis_id
        assert data["document_id"] == sample_document.id
    
    def test_analysis_get_nonexistent_result(self, test_client):
        """Test getting non-existent analysis result"""
        fake_analysis_id = str(uuid.uuid4())
        response = test_client.get(f"/api/analysis/analyze/{fake_analysis_id}")
        
        assert response.status_code == 404
    
    def test_chat_send_message(self, test_client):
        """Test sending chat message"""
        request_data = {
            "message": "What are the main security risks?",
            "analysis_context": {
                "components": [],
                "threats": []
            },
            "chat_history": []
        }
        
        # Mock LLM service to avoid external dependencies
        with patch('app.routers.chat.LLMService') as mock_llm:
            mock_instance = AsyncMock()
            mock_instance.chat_with_context.return_value = "The main security risks include..."
            mock_llm.return_value = mock_instance
            
            response = test_client.post("/api/chat", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "timestamp" in data
        assert data["response"] == "The main security risks include..."
    
    def test_chat_empty_message(self, test_client):
        """Test sending empty chat message"""
        request_data = {
            "message": "",
            "analysis_context": {},
            "chat_history": []
        }
        
        response = test_client.post("/api/chat", json=request_data)
        
        assert response.status_code == 400
    
    def test_chat_unsafe_content(self, test_client):
        """Test sending unsafe content in chat message"""
        request_data = {
            "message": "<script>alert('xss')</script>",
            "analysis_context": {},
            "chat_history": []
        }
        
        response = test_client.post("/api/chat", json=request_data)
        
        assert response.status_code == 400
    
    def test_chat_get_messages(self, test_client):
        """Test getting chat messages"""
        session_id = str(uuid.uuid4())
        
        # Create some test messages
        message1 = ChatMessageTable(
            id=str(uuid.uuid4()),
            session_id=session_id,
            role="user",
            content="Hello",
            timestamp=datetime.utcnow()
        )
        message2 = ChatMessageTable(
            id=str(uuid.uuid4()),
            session_id=session_id,
            role="assistant",
            content="Hi there!",
            timestamp=datetime.utcnow()
        )
        
        test_db.add(message1)
        test_db.add(message2)
        test_db.commit()
        
        response = test_client.get(f"/api/chat/sessions/{session_id}/messages")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["role"] == "user"
        assert data[1]["role"] == "assistant"
    
    def test_chat_get_messages_pagination(self, test_client):
        """Test chat messages pagination"""
        session_id = str(uuid.uuid4())
        
        # Create many test messages
        for i in range(10):
            message = ChatMessageTable(
                id=str(uuid.uuid4()),
                session_id=session_id,
                role="user" if i % 2 == 0 else "assistant",
                content=f"Message {i}",
                timestamp=datetime.utcnow() - timedelta(minutes=i)
            )
            test_db.add(message)
        
        test_db.commit()
        
        # Test with limit
        response = test_client.get(f"/api/chat/sessions/{session_id}/messages?limit=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 5
        
        # Test with offset
        response = test_client.get(f"/api/chat/sessions/{session_id}/messages?limit=5&offset=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 5
    
    def test_rate_limiting(self, test_client):
        """Test rate limiting on endpoints"""
        # Make multiple rapid requests to rate-limited endpoint
        responses = []
        for _ in range(35):  # Exceed the 30/minute limit
            response = test_client.post("/api/chat", json={
                "message": "Test message",
                "analysis_context": {},
                "chat_history": []
            })
            responses.append(response)
        
        # Should eventually hit rate limit
        rate_limited = any(r.status_code == 429 for r in responses)
        assert rate_limited, "Rate limiting should be enforced"
    
    def test_cors_headers(self, test_client):
        """Test CORS headers are present"""
        response = test_client.options("/api/auth/login")
        
        assert response.status_code == 200
        headers = response.headers
        assert "access-control-allow-origin" in headers
        assert "access-control-allow-methods" in headers
        assert "access-control-allow-headers" in headers
    
    def test_security_headers(self, test_client):
        """Test security headers are present"""
        response = test_client.get("/health")
        
        headers = response.headers
        assert "x-content-type-options" in headers
        assert "x-frame-options" in headers
        assert "x-xss-protection" in headers
        assert "referrer-policy" in headers
        assert "content-security-policy" in headers
    
    def test_error_handling(self, test_client):
        """Test proper error handling"""
        # Test 404 error
        response = test_client.get("/api/nonexistent/endpoint")
        assert response.status_code == 404
        
        # Test malformed JSON
        response = test_client.post("/api/chat", data="invalid json")
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_background_analysis_execution(self, test_db, sample_document):
        """Test background analysis execution"""
        from app.routers.analysis import _run_analysis_background
        
        analysis_id = str(uuid.uuid4())
        
        # Mock analysis service
        with patch('app.routers.analysis.AnalysisService') as mock_service_class:
            mock_service = AsyncMock()
            mock_service_class.return_value = mock_service
            
            await _run_analysis_background(
                analysis_id,
                sample_document.id,
                "security",
                {"framework": "OWASP"},
                "test_user"
            )
            
            # Verify service was called
            mock_service.perform_analysis.assert_called_once()
    
    def test_database_transaction_rollback(self, test_client, sample_document):
        """Test database transaction rollback on error"""
        # Mock database to raise exception
        with patch('app.database.SessionLocal') as mock_session_local:
            mock_session = MagicMock()
            mock_session.commit.side_effect = Exception("Database error")
            mock_session_local.return_value = mock_session
            
            request_data = {
                "document_id": sample_document.id,
                "analysis_type": "security"
            }
            
            response = test_client.post("/api/analysis/analyze", json=request_data)
            
            # Should handle database error gracefully
            assert response.status_code in [500, 503]
            mock_session.rollback.assert_called()
