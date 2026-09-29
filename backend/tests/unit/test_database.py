"""Unit tests for database operations and credential management."""

import json
import os
import uuid
from unittest.mock import MagicMock, patch

import pytest
from app.config import get_settings
from app.database import (
    CredentialManager,
    IntegrationCredentialsTable,
    UserTable,
    get_db,
    init_db,
)
from cryptography.fernet import Fernet
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def fernet_env(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setenv("FERNET_KEY", key)
    get_settings.cache_clear()
    yield key
    get_settings.cache_clear()


@pytest.fixture
def credential_manager(fernet_env):
    return CredentialManager()


class TestCredentialManager:
    def test_encrypt_decrypt_credentials(self, credential_manager):
        credentials = {
            "api_key": "sk-1234567890abcdef",
            "username": "test_user",
            "url": "https://example.com",
        }

        encrypted = credential_manager.encrypt_credentials(credentials)
        assert isinstance(encrypted, str)
        assert encrypted != json.dumps(credentials)

        decrypted = credential_manager.decrypt_credentials(encrypted)
        assert decrypted == credentials

    def test_decrypt_invalid_credentials(self, credential_manager):
        with pytest.raises(Exception):
            credential_manager.decrypt_credentials("not-valid-fernet-ciphertext")

    def test_uses_fernet_key_from_env(self, fernet_env):
        manager = CredentialManager()
        assert manager.key == fernet_env.encode()


class TestDatabaseOperations:
    @pytest.fixture
    def test_db(self):
        engine = create_engine("sqlite:///:memory:", echo=False)
        from app.database import Base

        Base.metadata.create_all(engine)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    def test_get_db_yields_session(self, test_db):
        gen = get_db()
        db_instance = next(gen)
        assert db_instance is not None
        gen.close()

    @pytest.mark.asyncio
    async def test_init_db(self):
        with patch("app.database.engine") as mock_engine:
            mock_conn = MagicMock()
            mock_engine.connect.return_value.__enter__.return_value = mock_conn

            with patch("app.database.Base") as mock_base:
                await init_db()
                mock_base.metadata.create_all.assert_called_once_with(bind=mock_engine)

    def test_integration_credentials_crud(self, test_db):
        creds = IntegrationCredentialsTable(
            id="test_integration",
            integration_name="test",
            integration_type="confluence",
            encrypted_credentials="encrypted_data",
            is_active=True,
        )
        test_db.add(creds)
        test_db.commit()

        retrieved = (
            test_db.query(IntegrationCredentialsTable)
            .filter(IntegrationCredentialsTable.integration_name == "test")
            .first()
        )
        assert retrieved is not None
        assert retrieved.integration_type == "confluence"

    def test_user_table_operations(self, test_db):
        user = UserTable(
            id="user123",
            email="test@example.com",
            name="Test User",
            role="developer",
        )
        test_db.add(user)
        test_db.commit()

        retrieved = (
            test_db.query(UserTable).filter(UserTable.email == "test@example.com").first()
        )
        assert retrieved is not None

        duplicate_user = UserTable(
            id=str(uuid.uuid4()),
            email="test@example.com",
            name="Another User",
            role="admin",
        )
        test_db.add(duplicate_user)
        with pytest.raises(Exception):
            test_db.commit()
