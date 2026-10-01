"""
Pytest configuration and test utilities
"""

import asyncio
import os
import tempfile
from unittest.mock import AsyncMock, MagicMock

# app.database reads DATABASE_URL at import time; set defaults before importing app.*
if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
if "SECRET_KEY" not in os.environ:
    os.environ["SECRET_KEY"] = "test_secret_key_32_characters_long_for_pytest"
if "FERNET_KEY" not in os.environ:
    # Valid Fernet key for credential_manager / integration tests
    os.environ["FERNET_KEY"] = "alJZ5w8iWUWWP5aCYUzyZOGuMjucD1-SNKkKcXweGIA="
os.environ["TESTING"] = "true"
os.environ["DISABLE_RATE_LIMIT"] = "true"
# Avoid real Pinecone/Notion/Confluence indexing during TestClient lifespan
os.environ["SKIP_STARTUP_INDEXING"] = "true"

import pytest
from app.database import Base, get_db
# Import application and database
from app.main import app
from app.rate_limit import limiter

# Ensure limiter stays off even if rate_limit was imported before env flags.
limiter.enabled = False
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Test configuration
TEST_DATABASE_URL = "sqlite:///:memory:"
TEST_ENVIRONMENT = {
    "SECRET_KEY": "test_secret_key_32_characters_long_for_testing",
    "DATABASE_URL": TEST_DATABASE_URL,
    "DEBUG": "true",
    "LOG_LEVEL": "debug",
    "OPENAI_API_KEY": "test_openai_key_for_testing",
    "ALLOWED_ORIGINS": "http://localhost:3000,http://127.0.0.1:3000",
    "ALLOWED_HOSTS": "localhost,127.0.0.1"
}

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="function")
def test_db():
    """Create test database session.

    SQLite :memory: databases are per-connection by default, and
    ``check_same_thread=True`` blocks use from any thread other than the
    creator. Starlette's TestClient dispatches requests on a worker thread, so
    for in-memory DBs we must use ``StaticPool`` to share a single connection
    across threads and disable the same-thread check.
    """
    engine = create_engine(
        TEST_DATABASE_URL,
        echo=False,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
        engine.dispose()

@pytest.fixture(scope="function")
def test_client(test_db):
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

@pytest.fixture(scope="function")
def mock_env():
    """Mock environment variables for testing"""
    original_env = {}
    
    # Store original values
    for key, value in TEST_ENVIRONMENT.items():
        original_env[key] = os.environ.get(key)
        os.environ[key] = value
    
    yield
    
    # Restore original values
    for key, original_value in original_env.items():
        if original_value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = original_value

@pytest.fixture
def sample_user():
    """Sample user for testing"""
    return {
        "id": "test_user_123",
        "email": "test@example.com",
        "name": "Test User",
        "role": "developer"
    }

@pytest.fixture
def sample_document():
    """Sample document for testing"""
    return {
        "id": "doc_123",
        "filename": "test_document.pdf",
        "document_type": "pdf",
        "content": "This is a test document content for security analysis.",
        "file_path": "/uploads/test_document.pdf",
        "size_bytes": 1024,
        "status": "uploaded"
    }

@pytest.fixture
def sample_analysis():
    """Sample analysis for testing"""
    return {
        "id": "analysis_123",
        "document_id": "doc_123",
        "timestamp": "2023-01-01T00:00:00Z",
        "components": [
            {"name": "authentication", "type": "security_component"}
        ],
        "threats": [
            {"severity": "high", "description": "SQL injection vulnerability"}
        ],
        "findings": [
            {"category": "injection", "risk": "high", "description": "SQL injection risk"}
        ],
        "detailed_risks": [
            {"impact": "data breach", "probability": "medium", "mitigation": "Use parameterized queries"}
        ],
        "gap_analysis": {
            "missing_information": ["input validation details"],
            "security_gaps": ["input validation"]
        },
        "summary": {
            "executive_summary": "Test analysis summary",
            "risk_overview": {
                "critical_count": 1,
                "high_count": 2,
                "medium_count": 3,
                "low_count": 1,
                "overall_risk_level": "high"
            }
        },
        "confidence_score": 0.8,
        "analysis_metadata": {
            "analysis_version": "2.1.0",
            "frameworks_used": ["OWASP"],
            "analysis_duration": 120
        }
    }

@pytest.fixture
def mock_llm_service():
    """Mock LLM service for testing"""
    service = AsyncMock()
    service.chat_with_context.return_value = "This is a mock AI response for testing."
    return service

@pytest.fixture
def mock_credential_manager():
    """Mock credential manager for testing"""
    manager = MagicMock()
    manager.encrypt_credentials.return_value = "encrypted_credentials"
    manager.decrypt_credentials.return_value = {
        "api_key": "test_key",
        "username": "test_user",
        "url": "https://test.com"
    }
    return manager

# Test utilities
def create_test_file(content: str = "Test content", filename: str = "test.txt") -> str:
    """Create a temporary test file"""
    with tempfile.NamedTemporaryFile(mode='w', suffix=filename, delete=False) as f:
        f.write(content)
        return f.name

def create_jwt_token(user_id: str = "test_user") -> str:
    """Create a test JWT token"""
    import datetime

    from jose import jwt
    
    payload = {
        "sub": user_id,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1),
        "iat": datetime.datetime.utcnow()
    }
    
    return jwt.encode(payload, TEST_ENVIRONMENT["SECRET_KEY"], algorithm="HS256")


@pytest.fixture
def registered_user(test_db):
    """Create an active non-admin user in the test DB."""
    from app.services import user_service

    email = f"user-{os.urandom(4).hex()}@example.com"
    user = user_service.create_user(
        test_db,
        email=email,
        password="CorrectHorseBattery9!",
        name="Test User",
        is_superuser=False,
    )
    return user


@pytest.fixture
def admin_user(test_db):
    """Create an active superuser in the test DB."""
    from app.services import user_service

    email = f"admin-{os.urandom(4).hex()}@example.com"
    user = user_service.create_user(
        test_db,
        email=email,
        password="CorrectHorseBattery9!",
        name="Admin User",
        role="admin",
        is_superuser=True,
    )
    return user


@pytest.fixture
def auth_headers(test_client, registered_user):
    """Bearer Authorization headers for registered_user (via /login/token)."""
    res = test_client.post(
        "/api/auth/login/token",
        json={"email": registered_user.email, "password": "CorrectHorseBattery9!"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_auth_headers(test_client, admin_user):
    """Bearer Authorization headers for admin_user."""
    res = test_client.post(
        "/api/auth/login/token",
        json={"email": admin_user.email, "password": "CorrectHorseBattery9!"},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def cookie_client(test_client, registered_user):
    """TestClient after cookie login for registered_user."""
    res = test_client.post(
        "/api/auth/login",
        json={"email": registered_user.email, "password": "CorrectHorseBattery9!"},
    )
    assert res.status_code == 200, res.text
    assert "access_token" in res.cookies
    return test_client

def assert_valid_response(response, expected_status: int = 200):
    """Assert response is valid and has expected status"""
    assert response.status_code == expected_status, f"Expected {expected_status}, got {response.status_code}"
    
    if expected_status == 200:
        assert response.json() is not None, "Response should contain JSON data"

def assert_error_response(response, expected_status: int, expected_detail: str = None):
    """Assert error response is valid"""
    assert response.status_code == expected_status, f"Expected {expected_status}, got {response.status_code}"
    
    if expected_detail:
        data = response.json()
        assert expected_detail in str(data.get("detail", "")), f"Expected '{expected_detail}' in error detail"

# Mock data generators
def generate_test_documents(count: int = 5):
    """Generate multiple test documents"""
    documents = []
    for i in range(count):
        documents.append({
            "id": f"doc_{i}",
            "filename": f"document_{i}.pdf",
            "document_type": "pdf",
            "content": f"Test content for document {i}",
            "file_path": f"/uploads/document_{i}.pdf",
            "size_bytes": 1000 * (i + 1),
            "status": "uploaded"
        })
    return documents

def generate_test_chat_messages(count: int = 5, session_id: str = "test_session"):
    """Generate multiple test chat messages"""
    messages = []
    for i in range(count):
        messages.append({
            "id": f"msg_{i}",
            "session_id": session_id,
            "role": "user" if i % 2 == 0 else "assistant",
            "content": f"Message {i}",
            "timestamp": f"2023-01-01T{i:02d}:00:00Z"
        })
    return messages

# Async test utilities
async def run_async_test(test_func, *args, **kwargs):
    """Run async test function"""
    return await test_func(*args, **kwargs)

# Database test utilities
def create_test_user(db, user_data=None):
    """Create test user in database"""
    from app.database import UserTable
    
    if user_data is None:
        user_data = {
            "id": "test_user_123",
            "email": "test@example.com",
            "name": "Test User",
            "role": "developer"
        }
    
    user = UserTable(**user_data)
    db.add(user)
    db.commit()
    return user

def create_test_document(db, doc_data=None):
    """Create test document in database"""
    from app.database import DocumentTable
    
    if doc_data is None:
        doc_data = {
            "id": "test_doc_123",
            "filename": "test.pdf",
            "document_type": "pdf",
            "content": "Test content",
            "file_path": "/uploads/test.pdf",
            "size_bytes": 1024,
            "status": "uploaded"
        }
    
    document = DocumentTable(**doc_data)
    db.add(document)
    db.commit()
    return document

# Performance test utilities
import time
from contextlib import contextmanager


@contextmanager
def measure_time():
    """Context manager to measure execution time"""
    start = time.time()
    yield
    end = time.time()
    print(f"Execution time: {end - start:.3f} seconds")

def assert_response_time(response, max_time: float = 5.0):
    """Assert response time is within acceptable limits"""
    # Note: This would require response time tracking in the actual implementation

# Security test utilities
def assert_security_headers(response):
    """Assert security headers are present"""
    headers = response.headers
    required_headers = [
        "x-content-type-options",
        "x-frame-options",
        "referrer-policy",
    ]

    for header in required_headers:
        assert header in headers, f"Missing security header: {header}"

def sanitize_test_data(data):
    """Sanitize test data for security testing"""
    if isinstance(data, str):
        # Remove potentially dangerous characters for testing
        dangerous_chars = ["<", ">", "&", "\"", "'"]
        for char in dangerous_chars:
            data = data.replace(char, "")
    return data

# Configuration for pytest
def pytest_configure(config):
    """Configure pytest with custom markers"""
    config.addinivalue_line(
        "markers", "unit: Mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: Mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "e2e: Mark test as an end-to-end test"
    )
    config.addinivalue_line(
        "markers", "slow: Mark test as slow running"
    )
    config.addinivalue_line(
        "markers", "security: Mark test as security-focused"
    )

def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers based on test location"""
    for item in items:
        # Add markers based on file location
        if "unit/" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "integration/" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "e2e/" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
        
        # Add slow marker for tests that might take longer
        if "test_database" in str(item.fspath) or "test_api" in str(item.fspath):
            item.add_marker(pytest.mark.slow)
