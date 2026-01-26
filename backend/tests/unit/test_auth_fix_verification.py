"""
Test to verify the authentication bypass fix is working correctly.

This test ensures that all endpoints now properly require authentication
and user isolation is working.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.routers.auth import create_access_token

# Create test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_auth_fix.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)

class TestAuthenticationFix:
    """Test suite to verify authentication bypass is fixed"""
    
    def get_auth_headers(self, user_id: str = "test_user"):
        """Helper to get auth headers for a specific user"""
        token = create_access_token(data={"sub": user_id})
        return {"Authorization": f"Bearer {token}"}
    
    def test_unauthenticated_access_blocked(self, client):
        """Test that unauthenticated requests are now blocked"""
        
        # Try to access API keys without authentication
        response = client.get("/api-keys")
        assert response.status_code == 401  # Should be unauthorized
        
        # Try to create API key without authentication
        api_key_data = {
            "provider": "openai",
            "api_key": "sk-test-key",
            "key_name": "Test Key"
        }
        response = client.post("/api-keys", json=api_key_data)
        assert response.status_code == 401  # Should be unauthorized
        
        # Try to access knowledge sources without authentication
        response = client.get("/knowledge-sources")
        assert response.status_code == 401  # Should be unauthorized
        
        # Try to access settings without authentication
        response = client.get("/settings/dark-mode")
        assert response.status_code == 401  # Should be unauthorized
        
        print("✅ SUCCESS: All unauthenticated requests properly blocked")
    
    def test_user_isolation_working(self, client):
        """Test that different users can't access each other's data"""
        
        # Create API key for user1
        headers1 = self.get_auth_headers("user1")
        api_key_data = {
            "provider": "openai",
            "api_key": "sk-user1-key",
            "key_name": "User 1 Key"
        }
        response = client.post("/api-keys", json=api_key_data, headers=headers1)
        assert response.status_code == 200
        
        # Create API key for user2
        headers2 = self.get_auth_headers("user2")
        api_key_data2 = {
            "provider": "anthropic",
            "api_key": "sk-user2-key",
            "key_name": "User 2 Key"
        }
        response = client.post("/api-keys", json=api_key_data2, headers=headers2)
        assert response.status_code == 200
        
        # User1 should only see their own key
        response = client.get("/api-keys", headers=headers1)
        assert response.status_code == 200
        keys1 = response.json()
        assert len(keys1) == 1
        assert keys1[0]["key_name"] == "User 1 Key"
        
        # User2 should only see their own key
        response = client.get("/api-keys", headers=headers2)
        assert response.status_code == 200
        keys2 = response.json()
        assert len(keys2) == 1
        assert keys2[0]["key_name"] == "User 2 Key"
        
        print("✅ SUCCESS: User isolation is working correctly")
    
    def test_knowledge_source_isolation(self, client):
        """Test that knowledge sources are properly isolated by user"""
        
        # Create knowledge source for user1
        headers1 = self.get_auth_headers("user1")
        knowledge_data = {
            "name": "User 1 Knowledge",
            "description": "User 1's private knowledge",
            "source_type": "custom",
            "content": "User 1 sensitive content",
            "security_category": "authentication"
        }
        response = client.post("/knowledge-sources", json=knowledge_data, headers=headers1)
        assert response.status_code == 200
        
        # User2 should not see user1's knowledge sources
        headers2 = self.get_auth_headers("user2")
        response = client.get("/knowledge-sources", headers=headers2)
        assert response.status_code == 200
        sources = response.json()
        assert len(sources) == 0  # User2 should see no sources
        
        # User1 should see their own knowledge source
        response = client.get("/knowledge-sources", headers=headers1)
        assert response.status_code == 200
        sources1 = response.json()
        assert len(sources1) == 1
        assert sources1[0]["name"] == "User 1 Knowledge"
        
        print("✅ SUCCESS: Knowledge source isolation is working correctly")
    
    def test_settings_isolation(self, client):
        """Test that settings are properly isolated by user"""
        
        # Set dark mode for user1
        headers1 = self.get_auth_headers("user1")
        response = client.post("/settings/dark-mode", params={"dark_mode": True}, headers=headers1)
        assert response.status_code == 200
        
        # User2 should not see user1's setting
        headers2 = self.get_auth_headers("user2")
        response = client.get("/settings/dark-mode", headers=headers2)
        assert response.status_code == 200
        setting2 = response.json()
        assert setting2["dark_mode"] == False  # Default value
        
        # User1 should see their own setting
        response = client.get("/settings/dark-mode", headers=headers1)
        assert response.status_code == 200
        setting1 = response.json()
        assert setting1["dark_mode"] == True  # User1's setting
        
        print("✅ SUCCESS: Settings isolation is working correctly")
    
    def test_moderation_endpoints_protected(self, client):
        """Test that moderation endpoints require authentication"""
        
        # Try to check content without authentication
        response = client.post("/moderation/check", json={
            "content": "test content",
            "content_type": "input"
        })
        assert response.status_code == 401
        
        # Try to get stats without authentication
        response = client.get("/moderation/stats")
        assert response.status_code == 401
        
        # With authentication, should work (even if stats are empty)
        headers = self.get_auth_headers("test_user")
        response = client.get("/moderation/stats", headers=headers)
        assert response.status_code == 200
        
        print("✅ SUCCESS: Moderation endpoints are properly protected")

if __name__ == "__main__":
    # Run this test to verify the authentication fix
    print("🔒 Testing Authentication Fix Verification")
    print("=" * 50)
    
    pytest.main([__file__, "-v", "-s"])
