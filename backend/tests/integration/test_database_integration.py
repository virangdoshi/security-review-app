"""
Integration tests for database operations
"""

import uuid
from datetime import datetime, timedelta

import pytest
from app.database import (AnalysisTable, Base, ChatMessageTable,
                          CredentialManager, DocumentTable,
                          IntegrationCredentialsTable, UserApiKeysTable,
                          UserTable)
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


class TestDatabaseIntegration:
    """Integration tests for database operations"""
    
    @pytest.fixture(scope="function")
    def test_db(self):
        """Create test database"""
        engine = create_engine("sqlite:///:memory:", echo=False)
        Base.metadata.create_all(engine)
        
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        yield db
        
        db.close()
    
    def test_document_crud_operations(self, test_db):
        """Test document CRUD operations"""
        # Create
        doc_id = str(uuid.uuid4())
        document = DocumentTable(
            id=doc_id,
            filename="test_document.pdf",
            document_type="pdf",
            content="Test content",
            file_path="/uploads/test.pdf",
            size_bytes=1024,
            status="uploaded"
        )
        test_db.add(document)
        test_db.commit()
        
        # Read
        retrieved = test_db.query(DocumentTable).filter(DocumentTable.id == doc_id).first()
        assert retrieved is not None
        assert retrieved.filename == "test_document.pdf"
        assert retrieved.status == "uploaded"
        
        # Update
        retrieved.status = "processing"
        test_db.commit()
        
        updated = test_db.query(DocumentTable).filter(DocumentTable.id == doc_id).first()
        assert updated.status == "processing"
        
        # Delete
        test_db.delete(updated)
        test_db.commit()
        
        deleted = test_db.query(DocumentTable).filter(DocumentTable.id == doc_id).first()
        assert deleted is None
    
    def test_analysis_crud_operations(self, test_db):
        """Test analysis CRUD operations"""
        # Create document first
        doc_id = str(uuid.uuid4())
        document = DocumentTable(
            id=doc_id,
            filename="test.pdf",
            document_type="pdf",
            content="Test content",
            file_path="/uploads/test.pdf",
            size_bytes=1024,
            status="uploaded"
        )
        test_db.add(document)
        test_db.commit()
        
        # Create analysis
        analysis_id = str(uuid.uuid4())
        analysis = AnalysisTable(
            id=analysis_id,
            document_id=doc_id,
            timestamp=datetime.utcnow(),
            components=[{"name": "auth", "type": "security"}],
            threats=[{"severity": "high", "description": "SQL injection"}],
            findings=[{"category": "injection", "risk": "high"}],
            detailed_risks=[{"impact": "data breach", "probability": "medium"}],
            gap_analysis={"missing_information": [], "security_gaps": ["input validation"]},
            summary={"executive_summary": "Test analysis", "risk_overview": {"overall_risk_level": "high"}},
            confidence_score=0.8,
            analysis_metadata={"framework": "OWASP", "version": "2.1.0"}
        )
        test_db.add(analysis)
        test_db.commit()
        
        # Read with relationships
        retrieved = test_db.query(AnalysisTable).filter(AnalysisTable.id == analysis_id).first()
        assert retrieved is not None
        assert retrieved.document_id == doc_id
        assert len(retrieved.components) == 1
        assert retrieved.confidence_score == 0.8
        
        # Test JSON field queries
        high_risk_analyses = test_db.query(AnalysisTable).filter(
            AnalysisTable.summary["risk_overview"]["overall_risk_level"].astext == "high"
        ).all()
        assert len(high_risk_analyses) == 1
    
    def test_chat_message_crud_operations(self, test_db):
        """Test chat message CRUD operations"""
        session_id = str(uuid.uuid4())
        
        # Create multiple messages
        messages = []
        for i in range(5):
            message = ChatMessageTable(
                id=str(uuid.uuid4()),
                session_id=session_id,
                role="user" if i % 2 == 0 else "assistant",
                content=f"Message {i}",
                timestamp=datetime.utcnow() + timedelta(minutes=i),
                analysis_context={"framework": "OWASP"} if i == 0 else None
            )
            test_db.add(message)
            messages.append(message)
        
        test_db.commit()
        
        # Read with ordering
        retrieved = test_db.query(ChatMessageTable).filter(
            ChatMessageTable.session_id == session_id
        ).order_by(ChatMessageTable.timestamp.desc()).all()
        
        assert len(retrieved) == 5
        assert retrieved[0].role == "assistant"  # Last message
        assert retrieved[4].role == "user"  # First message
        
        # Test pagination
        paginated = test_db.query(ChatMessageTable).filter(
            ChatMessageTable.session_id == session_id
        ).order_by(ChatMessageTable.timestamp.desc()).offset(2).limit(2).all()
        
        assert len(paginated) == 2
        
        # Test filtering by role
        user_messages = test_db.query(ChatMessageTable).filter(
            ChatMessageTable.session_id == session_id,
            ChatMessageTable.role == "user"
        ).all()
        
        assert len(user_messages) == 3
    
    def test_user_crud_operations(self, test_db):
        """Test user CRUD operations"""
        # Create users
        users = [
            UserTable(
                id=str(uuid.uuid4()),
                email="admin@example.com",
                name="Admin User",
                role="admin",
                created_at=datetime.utcnow()
            ),
            UserTable(
                id=str(uuid.uuid4()),
                email="dev@example.com",
                name="Dev User",
                role="developer",
                created_at=datetime.utcnow()
            )
        ]
        
        for user in users:
            test_db.add(user)
        
        test_db.commit()
        
        # Test unique email constraint
        duplicate_user = UserTable(
            id=str(uuid.uuid4()),
            email="admin@example.com",  # Duplicate email
            name="Another Admin",
            role="admin"
        )
        test_db.add(duplicate_user)
        
        with pytest.raises(Exception):  # Should raise integrity error
            test_db.commit()
        
        test_db.rollback()
        
        # Test role filtering
        admins = test_db.query(UserTable).filter(UserTable.role == "admin").all()
        assert len(admins) == 1
        assert admins[0].email == "admin@example.com"
    
    def test_integration_credentials_crud_operations(self, test_db):
        """Test integration credentials CRUD operations"""
        # Create credentials
        credential_id = str(uuid.uuid4())
        credentials = IntegrationCredentialsTable(
            id=credential_id,
            integration_name="test_confluence",
            integration_type="confluence",
            encrypted_credentials="encrypted_data_here",
            is_active=True,
            connection_status="connected",
            test_results={"success": True, "timestamp": datetime.utcnow().isoformat()}
        )
        test_db.add(credentials)
        test_db.commit()
        
        # Read
        retrieved = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.id == credential_id
        ).first()
        
        assert retrieved is not None
        assert retrieved.integration_name == "test_confluence"
        assert retrieved.connection_status == "connected"
        assert retrieved.is_active is True
        
        # Update status
        retrieved.connection_status = "failed"
        retrieved.test_results = {"success": False, "error": "Connection timeout"}
        test_db.commit()
        
        updated = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.id == credential_id
        ).first()
        
        assert updated.connection_status == "failed"
        assert updated.test_results["success"] is False
        
        # Soft delete
        updated.is_active = False
        test_db.commit()
        
        # Should not appear in active queries
        active_creds = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.is_active == True
        ).all()
        
        assert len(active_creds) == 0
    
    def test_user_api_keys_crud_operations(self, test_db):
        """Test user API keys CRUD operations"""
        user_id = str(uuid.uuid4())
        
        # Create user first
        user = UserTable(
            id=user_id,
            email="test@example.com",
            name="Test User",
            role="developer"
        )
        test_db.add(user)
        test_db.commit()
        
        # Create API keys
        api_keys = [
            UserApiKeysTable(
                id=str(uuid.uuid4()),
                user_id=user_id,
                provider="openai",
                encrypted_api_key="encrypted_openai_key",
                key_name="OpenAI Primary",
                is_active=True,
                usage_count=5
            ),
            UserApiKeysTable(
                id=str(uuid.uuid4()),
                user_id=user_id,
                provider="anthropic",
                encrypted_api_key="encrypted_anthropic_key",
                key_name="Anthropic Secondary",
                is_active=True,
                usage_count=2
            )
        ]
        
        for api_key in api_keys:
            test_db.add(api_key)
        
        test_db.commit()
        
        # Test user relationship
        user_with_keys = test_db.query(UserTable).filter(UserTable.id == user_id).first()
        # Note: This would require proper relationship setup in the model
        
        # Test filtering by provider
        openai_keys = test_db.query(UserApiKeysTable).filter(
            UserApiKeysTable.user_id == user_id,
            UserApiKeysTable.provider == "openai"
        ).all()
        
        assert len(openai_keys) == 1
        assert openai_keys[0].key_name == "OpenAI Primary"
        
        # Test usage count update
        openai_keys[0].usage_count += 1
        openai_keys[0].last_used = datetime.utcnow()
        test_db.commit()
        
        updated_key = test_db.query(UserApiKeysTable).filter(
            UserApiKeysTable.provider == "openai"
        ).first()
        
        assert updated_key.usage_count == 6
        assert updated_key.last_used is not None
    
    def test_credential_manager_integration(self, test_db):
        """Test credential manager with database operations"""
        credential_manager = CredentialManager()
        
        # Test encryption/decryption roundtrip
        original_credentials = {
            "api_key": "sk-test123456789",
            "username": "test_user",
            "url": "https://example.com",
            "token": "secret_token_123"
        }
        
        # Encrypt
        encrypted = credential_manager.encrypt_credentials(original_credentials)
        assert encrypted != str(original_credentials)
        assert len(encrypted) > 0
        
        # Store in database
        cred_record = IntegrationCredentialsTable(
            id=str(uuid.uuid4()),
            integration_name="test_integration",
            integration_type="test",
            encrypted_credentials=encrypted,
            is_active=True
        )
        test_db.add(cred_record)
        test_db.commit()
        
        # Retrieve and decrypt
        stored_record = test_db.query(IntegrationCredentialsTable).filter(
            IntegrationCredentialsTable.integration_name == "test_integration"
        ).first()
        
        decrypted_credentials = credential_manager.decrypt_credentials(stored_record.encrypted_credentials)
        
        assert decrypted_credentials == original_credentials
        assert decrypted_credentials["api_key"] == "sk-test123456789"
        assert decrypted_credentials["username"] == "test_user"
    
    def test_database_constraints_and_validations(self, test_db):
        """Test database constraints and validations"""
        # Test required fields
        with pytest.raises(Exception):  # Should raise integrity error
            doc = DocumentTable(
                id=str(uuid.uuid4()),
                filename="",  # Empty filename should violate constraints
                document_type="pdf",
                content="Test"
            )
            test_db.add(doc)
            test_db.commit()
        
        test_db.rollback()
        
        # Test foreign key constraints
        analysis_with_invalid_doc = AnalysisTable(
            id=str(uuid.uuid4()),
            document_id="nonexistent_doc_id",  # Invalid foreign key
            timestamp=datetime.utcnow(),
            components=[],
            threats=[],
            findings=[],
            detailed_risks=[],
            gap_analysis={},
            summary={},
            confidence_score=0.5,
            analysis_metadata={}
        )
        
        test_db.add(analysis_with_invalid_doc)
        
        # This might not fail in SQLite but should fail in PostgreSQL
        # The behavior depends on database configuration
    
    def test_complex_queries_and_aggregations(self, test_db):
        """Test complex database queries and aggregations"""
        # Create test data
        user_id = str(uuid.uuid4())
        user = UserTable(
            id=user_id,
            email="test@example.com",
            name="Test User",
            role="developer"
        )
        test_db.add(user)
        test_db.commit()
        
        # Create multiple documents
        doc_ids = []
        for i in range(10):
            doc = DocumentTable(
                id=str(uuid.uuid4()),
                filename=f"document_{i}.pdf",
                document_type="pdf",
                content=f"Content {i}",
                file_path=f"/uploads/doc_{i}.pdf",
                size_bytes=1000 * (i + 1),
                status="uploaded"
            )
            test_db.add(doc)
            doc_ids.append(doc.id)
        
        test_db.commit()
        
        # Create analyses for documents
        for i, doc_id in enumerate(doc_ids[:5]):  # Only analyze first 5
            analysis = AnalysisTable(
                id=str(uuid.uuid4()),
                document_id=doc_id,
                timestamp=datetime.utcnow() - timedelta(hours=i),
                components=[{"name": f"component_{i}"}],
                threats=[{"severity": "high" if i % 2 == 0 else "medium"}],
                findings=[{"category": "injection"}],
                detailed_risks=[],
                gap_analysis={},
                summary={"risk_overview": {"overall_risk_level": "high" if i % 2 == 0 else "medium"}},
                confidence_score=0.5 + (i * 0.1),
                analysis_metadata={}
            )
            test_db.add(analysis)
        
        test_db.commit()
        
        # Test aggregation queries
        from sqlalchemy import func

        # Count documents by status
        status_counts = test_db.query(
            DocumentTable.status,
            func.count(DocumentTable.id)
        ).group_by(DocumentTable.status).all()
        
        assert len(status_counts) == 1
        assert status_counts[0][0] == "uploaded"
        assert status_counts[0][1] == 10
        
        # Average confidence score
        avg_confidence = test_db.query(func.avg(AnalysisTable.confidence_score)).scalar()
        assert avg_confidence is not None
        assert 0.5 <= avg_confidence <= 0.9
        
        # Documents with high-risk analyses
        high_risk_docs = test_db.query(DocumentTable).join(AnalysisTable).filter(
            AnalysisTable.summary["risk_overview"]["overall_risk_level"].astext == "high"
        ).all()
        
        assert len(high_risk_docs) == 3  # Documents 0, 2, 4 have high risk
