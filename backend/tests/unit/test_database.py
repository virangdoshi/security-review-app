"""
Unit tests for database operations and credential management
"""

import json
import os
import tempfile
from unittest.mock import MagicMock, patch

import pytest
from app.database import (CredentialManager, IntegrationCredentialsTable,
                          UserTable, get_db, init_db)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class TestCredentialManager:
    """Test credential encryption and decryption"""
    
    @pytest.fixture
    def temp_key_file(self):
        """Create temporary key file for testing"""
        with tempfile.NamedTemporaryFile(delete=False, mode='wb') as f:
            yield f.name
        os.unlink(f.name)
    
    @pytest.fixture
    def credential_manager(self, temp_key_file):
        """Create credential manager with temp key file"""
        with patch.dict(os.environ, {"ENCRYPTION_KEY_FILE": temp_key_file}):
            manager = CredentialManager()
            yield manager
    
    def test_encrypt_decrypt_credentials(self, credential_manager):
        """Test credential encryption and decryption"""
        credentials = {
            "api_key": "sk-1234567890abcdef",
            "username": "test_user",
            "url": "https://example.com"
        }
        
        # Encrypt
        encrypted = credential_manager.encrypt_credentials(credentials)
        assert isinstance(encrypted, str)
        assert encrypted != json.dumps(credentials)
        
        # Decrypt
        decrypted = credential_manager.decrypt_credentials(encrypted)
        assert decrypted == credentials
    
    def test_encrypt_invalid_credentials(self, credential_manager):
        """Test encryption with invalid credentials"""
        with pytest.raises(ValueError, match="Credentials must be a non-empty dictionary"):
            credential_manager.encrypt_credentials(None)
        
        with pytest.raises(ValueError, match="Credentials must be a non-empty dictionary"):
            credential_manager.encrypt_credentials({})
        
        with pytest.raises(ValueError, match="Credentials must be a non-empty dictionary"):
            credential_manager.encrypt_credentials("invalid")
    
    def test_decrypt_invalid_credentials(self, credential_manager):
        """Test decryption with invalid data"""
        with pytest.raises(ValueError, match="Invalid encrypted credentials format"):
            credential_manager.decrypt_credentials(None)
        
        with pytest.raises(ValueError, match="Invalid encrypted credentials format"):
            credential_manager.decrypt_credentials("")
        
        with pytest.raises(ValueError, match="Decryption failed"):
            credential_manager.decrypt_credentials("invalid_base64")
    
    def test_key_generation(self, temp_key_file):
        """Test encryption key generation"""
        # First run should create key
        with patch.dict(os.environ, {"ENCRYPTION_KEY_FILE": temp_key_file}):
            manager1 = CredentialManager()
            key1 = manager1.key
        
        # Second run should load existing key
        with patch.dict(os.environ, {"ENCRYPTION_KEY_FILE": temp_key_file}):
            manager2 = CredentialManager()
            key2 = manager2.key
        
        assert key1 == key2
        assert len(key1) == 44  # Fernet key length
    
    def test_environment_key_override(self):
        """Test environment variable key override"""
        env_key = "c2VjdXJlX2tleV9mb3JfdGVzdGluZ19wdXJwb3Nlcw=="  # base64 encoded
        with patch.dict(os.environ, {"ENCRYPTION_KEY": env_key}):
            manager = CredentialManager()
            assert manager.key == env_key.encode()

class TestDatabaseOperations:
    """Test database operations"""
    
    @pytest.fixture
    def test_db(self):
        """Create in-memory test database"""
        engine = create_engine("sqlite:///:memory:", echo=False)
        from app.database import Base
        Base.metadata.create_all(engine)
        
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        yield db
        
        db.close()
    
    def test_get_db_context_manager(self, test_db):
        """Test database context manager"""
        # Test normal operation
        db_gen = get_db()
        db_instance = next(db_gen)
        
        assert db_instance is not None
        
        # Test exception handling
        with pytest.raises(Exception):
            try:
                next(db_gen)
            except StopIteration:
                # Context manager should close the session
                pass
    
    @pytest.mark.asyncio
    async def test_init_db(self):
        """Test database initialization"""
        with patch('app.database.engine') as mock_engine:
            mock_conn = MagicMock()
            mock_engine.connect.return_value.__enter__.return_value = mock_conn
            
            with patch('app.database.Base') as mock_base:
                await init_db()
                
                # Verify tables were created
                mock_base.metadata.create_all.assert_called_once_with(bind=mock_engine)
    
    def test_integration_credentials_crud(self, test_db):
        """Test integration credentials CRUD operations"""
        # Create
        creds = IntegrationCredentialsTable(
            id="test_integration",
            integration_name="test",
            integration_type="confluence",
            encrypted_credentials="encrypted_data",
            is_active=True
        )
        test_db.add(creds)
        test_db.commit()
        
        # Read
        retrieved = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.integration_name == "test"
        ).first()
        assert retrieved is not None
        assert retrieved.integration_type == "confluence"
        
        # Update
        retrieved.is_active = False
        test_db.commit()
        
        updated = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.integration_name == "test"
        ).first()
        assert updated.is_active is False
        
        # Delete (soft delete)
        test_db.delete(updated)
        test_db.commit()
        
        deleted = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.integration_name == "test"
        ).first()
        assert deleted is None
    
    def test_user_table_operations(self, test_db):
        """Test user table operations"""
        # Create user
        user = UserTable(
            id="user123",
            email="test@example.com",
            name="Test User",
            role="developer"
        )
        test_db.add(user)
        test_db.commit()
        
        # Retrieve user
        retrieved = test_db.query(UserTable).filter(
            UserTable.email == "test@example.com"
        ).first()
        assert retrieved is not None
        assert retrieved.name == "Test User"
        assert retrieved.role == "developer"
        
        # Test unique constraint
        duplicate_user = UserTable(
            id="user456",
            email="test@example.com",  # Same email
            name="Another User",
            role="admin"
        )
        test_db.add(duplicate_user)
        
        with pytest.raises(Exception):  # Should raise integrity error
            test_db.commit()

class TestDatabaseSecurity:
    """Test database security features"""
    
    def test_database_url_validation(self):
        """Test database URL security validation"""
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://user:pass@localhost/db"}):
            with patch('app.database.logger') as mock_logger:
                pass

                # Should log warning for localhost with password
                mock_logger.warning.assert_called()
