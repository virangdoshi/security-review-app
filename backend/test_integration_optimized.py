"""
Integration Tests for One-Shot Optimization

Tests the complete integration of one-shot optimization across all endpoints:
- Main analysis endpoints
- Integration routers (Confluence, Export, Jira)
- Background tasks
- Error handling
"""

import asyncio
import json
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock, patch

from app.main import app
from app.database import SessionLocal, get_db
from app.models import AnalysisRequest
from app.services.optimized_analysis_service import OptimizedAnalysisService


class TestOneShotIntegration:
    """Integration tests for one-shot optimization"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        return TestClient(app)
    
    @pytest.fixture
    def db_session(self):
        """Create test database session"""
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    @pytest.fixture
    def mock_analysis_response(self):
        """Mock analysis response for testing"""
        return {
            "analysis_id": "test_analysis_id",
            "document_id": "test_doc_id",
            "document_title": "Test Document",
            "timestamp": "2026-01-29T03:45:00Z",
            "status": "completed",
            "components": [
                {
                    "id": "comp_1",
                    "name": "Web App",
                    "type": "frontend",
                    "description": "React application",
                    "trust_boundary": "external",
                    "technologies": ["React", "TypeScript"],
                    "data_classification": "public"
                }
            ],
            "threats": [
                {
                    "id": "threat_1",
                    "category": "Spoofing",
                    "title": "Auth Bypass",
                    "description": "Authentication can be bypassed",
                    "component": "Web App",
                    "likelihood": "medium",
                    "impact": "high",
                    "risk_score": 7.5,
                    "mitigation": "Implement MFA",
                    "attack_vector": "Credential stuffing",
                    "cwe_ids": ["CWE-287"],
                    "mitre_techniques": ["T1110"]
                }
            ],
            "findings": [
                {
                    "id": "finding_1",
                    "title": "Missing Auth",
                    "description": "No authentication implemented",
                    "severity": "critical",
                    "priority": "P0",
                    "component": "Web App",
                    "recommendation": "Add authentication",
                    "evidence": "No auth endpoints found",
                    "owasp_category": "A07:2021",
                    "cwe_ids": ["CWE-287"],
                    "cvss_score": 9.8,
                    "source_type": "internal_mandatory"
                }
            ],
            "detailed_risks": [],
            "gap_analysis": {
                "missing_information": [],
                "unclear_requirements": [],
                "security_gaps": []
            },
            "summary": {
                "executive_summary": "Test analysis completed",
                "key_findings": ["Missing Auth"],
                "risk_overview": {
                    "critical_count": 1,
                    "high_count": 0,
                    "medium_count": 0,
                    "low_count": 0,
                    "overall_risk_level": "critical"
                },
                "compliance_status": {
                    "compliant_areas": [],
                    "non_compliant_areas": ["Authentication"],
                    "overall_status": "non_compliant"
                }
            },
            "confidence_score": 0.85,
            "analysis_metadata": {
                "analysis_version": "3.0.0-optimized",
                "frameworks_used": ["STRIDE", "OWASP Top 10", "MITRE ATT&CK"],
                "optimization": "one_shot_llm",
                "llm_calls_required": 1,
                "llm_calls_saved": 3,
                "image_analysis": {
                    "images_processed": 0,
                    "security_relevant_images": 0
                }
            },
            "raw_llm_output": '{"test": "response"}'
        }
    
    def test_analysis_endpoint_uses_optimized_service(self, client, mock_analysis_response):
        """Test that main analysis endpoint uses optimized service"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            
            # Mock the analysis methods
            mock_service.perform_analysis = AsyncMock(return_value=mock_analysis_response)
            mock_service._save_analysis = AsyncMock()
            
            # Mock document service
            with patch('app.routers.analysis.DocumentService') as mock_doc_service:
                mock_doc_service.return_value.get_document.return_value = MagicMock()
                
                # Test synchronous analysis
                response = client.post("/analyze", json={
                    "document_id": "test_doc_id",
                    "analysis_type": "security",
                    "options": {"sync": True}
                })
            
            assert response.status_code == 200
            result = response.json()
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            
            # Verify one-shot optimization metadata
            assert result["analysis_metadata"]["optimization"] == "one_shot_llm"
            assert result["analysis_metadata"]["llm_calls_required"] == 1
            assert result["analysis_metadata"]["llm_calls_saved"] == 3
    
    def test_get_analysis_endpoint_uses_optimized_service(self, client, mock_analysis_response):
        """Test that get analysis endpoint uses optimized service"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.get_analysis = AsyncMock(return_value=mock_analysis_response)
            
            response = client.get("/analyze/test_analysis_id")
            
            assert response.status_code == 200
            result = response.json()
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.get_analysis.assert_called_with("test_analysis_id")
            
            # Verify optimization metadata
            assert result["analysis_metadata"]["optimization"] == "one_shot_llm"
    
    def test_list_analyses_endpoint_uses_optimized_service(self, client):
        """Test that list analyses endpoint uses optimized service"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.list_analyses = AsyncMock(return_value=[])
            
            response = client.get("/analyses")
            
            assert response.status_code == 200
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.list_analyses.assert_called_with(0, 50)
    
    def test_delete_analysis_endpoint_uses_optimized_service(self, client):
        """Test that delete analysis endpoint uses optimized service"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.delete_analysis = AsyncMock(return_value=True)
            
            response = client.delete("/analyses/test_analysis_id")
            
            assert response.status_code == 200
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.delete_analysis.assert_called_with("test_analysis_id")
    
    def test_confluence_integration_uses_optimized_service(self, client, mock_analysis_response):
        """Test that Confluence integration uses optimized service"""
        
        with patch('app.routers.confluence.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.get_analysis = AsyncMock(return_value=mock_analysis_response)
            
            # Mock credentials service
            with patch('app.routers.confluence.IntegrationCredentialsService') as mock_creds:
                mock_creds.get_credentials.return_value = {
                    "url": "https://test.atlassian.net",
                    "username": "test@example.com",
                    "api_token": "test_token"
                }
                
                # Mock HTTP client
                with patch('app.routers.confluence.aiohttp.ClientSession') as mock_session:
                    mock_session_instance = MagicMock()
                    mock_session.return_value.__aenter__.return_value = mock_session_instance
                    mock_session_instance.post.return_value.__aenter__.return_value.status = 200
                    
                    response = client.post("/save-to-confluence", json={
                        "analysis_id": "test_analysis_id",
                        "space_key": "TEST",
                        "page_title": "Test Analysis"
                    })
            
            assert response.status_code == 200
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.get_analysis.assert_called_with("test_analysis_id")
    
    def test_export_integration_uses_optimized_service(self, client, mock_analysis_response):
        """Test that export integration uses optimized service"""
        
        with patch('app.routers.export.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.get_analysis = AsyncMock(return_value=mock_analysis_response)
            
            # Mock PDF generation
            with patch('app.routers.export.generate_pdf_export') as mock_pdf:
                mock_pdf.return_value = "/tmp/test.pdf"
                
                response = client.post("/export", json={
                    "analysis_id": "test_analysis_id",
                    "format": "pdf",
                    "audience": "technical",
                    "include_sections": ["summary", "findings"]
                })
            
            assert response.status_code == 200
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.get_analysis.assert_called_with("test_analysis_id")
    
    def test_jira_integration_uses_optimized_service(self, client, mock_analysis_response):
        """Test that Jira integration uses optimized service"""
        
        with patch('app.routers.jira.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.get_analysis = AsyncMock(return_value=mock_analysis_response)
            
            # Mock credentials
            with patch('app.routers.jira._get_jira_credentials_with_fallback') as mock_creds:
                mock_creds.return_value = {
                    "url": "https://test.atlassian.net",
                    "username": "test@example.com",
                    "api_token": "test_token"
                }
                
                # Mock HTTP client
                with patch('app.routers.jira.aiohttp.ClientSession') as mock_session:
                    mock_session_instance = MagicMock()
                    mock_session.return_value.__aenter__.return_value = mock_session_instance
                    mock_session_instance.post.return_value.__aenter__.return_value.status = 201
                    
                    response = client.post("/create-jira-tickets", json={
                        "analysis_id": "test_analysis_id",
                        "project_key": "SEC",
                        "issue_type": "Bug"
                    })
            
            assert response.status_code == 200
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.get_analysis.assert_called_with("test_analysis_id")
    
    def test_background_task_uses_optimized_service(self):
        """Test that background tasks use optimized service"""
        
        from app.routers.analysis import _run_analysis_background
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.perform_analysis = AsyncMock(return_value=MagicMock())
            
            # Mock database session
            with patch('app.routers.analysis.SessionLocal') as mock_session_local:
                mock_db = MagicMock()
                mock_session_local.return_value = mock_db
                mock_db.execute.return_value = None
                
                # Run background task
                asyncio.run(_run_analysis_background(
                    "test_analysis_id",
                    "test_doc_id", 
                    "security",
                    {},
                    "test_user"
                ))
            
            # Verify optimized service was used
            mock_service_class.assert_called_with(mock_db, user_id="test_user")
            mock_service.perform_analysis.assert_called_with(
                "test_analysis_id",
                "test_doc_id", 
                "security",
                {}
            )
    
    def test_analysis_status_endpoint_uses_optimized_service(self, client, mock_analysis_response):
        """Test that analysis status endpoint uses optimized service"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.get_analysis = AsyncMock(return_value=mock_analysis_response)
            
            response = client.get("/analyze/test_analysis_id/status")
            
            assert response.status_code == 200
            result = response.json()
            
            # Verify optimized service was used
            mock_service_class.assert_called()
            mock_service.get_analysis.assert_called_with("test_analysis_id")
            
            # Verify status response structure
            assert "analysis_id" in result
            assert "status" in result
            assert "findings_count" in result
            assert "components_count" in result
            assert "confidence_score" in result
    
    def test_error_handling_optimized_service(self, client):
        """Test error handling when optimized service fails"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.perform_analysis = AsyncMock(side_effect=Exception("Service error"))
            mock_service._save_analysis = AsyncMock()
            
            # Mock document service
            with patch('app.routers.analysis.DocumentService') as mock_doc_service:
                mock_doc_service.return_value.get_document.return_value = MagicMock()
                
                response = client.post("/analyze", json={
                    "document_id": "test_doc_id",
                    "analysis_type": "security",
                    "options": {"sync": True}
                })
            
            # Should handle error gracefully
            assert response.status_code == 200
            result = response.json()
            assert result["status"] == "failed"
            assert len(result["findings"]) > 0
            assert "error" in result["findings"][0]["title"].lower()
    
    def test_performance_metrics_in_response(self, client, mock_analysis_response):
        """Test that performance metrics are included in responses"""
        
        with patch('app.routers.analysis.OptimizedAnalysisService') as mock_service_class:
            mock_service = MagicMock()
            mock_service_class.return_value = mock_service
            mock_service.perform_analysis = AsyncMock(return_value=mock_analysis_response)
            mock_service._save_analysis = AsyncMock()
            
            # Mock document service
            with patch('app.routers.analysis.DocumentService') as mock_doc_service:
                mock_doc_service.return_value.get_document.return_value = MagicMock()
                
                response = client.post("/analyze", json={
                    "document_id": "test_doc_id",
                    "analysis_type": "security",
                    "options": {"sync": True}
                })
            
            assert response.status_code == 200
            result = response.json()
            
            # Verify performance metrics
            metadata = result["analysis_metadata"]
            assert "optimization" in metadata
            assert "llm_calls_required" in metadata
            assert "llm_calls_saved" in metadata
            assert metadata["optimization"] == "one_shot_llm"
            assert metadata["llm_calls_required"] == 1
            assert metadata["llm_calls_saved"] >= 1


class TestOptimizedServiceMethods:
    """Test individual optimized service methods"""
    
    @pytest.fixture
    def optimized_service(self, db_session):
        """Create optimized service for testing"""
        return OptimizedAnalysisService(db_session, user_id="test_user")
    
    @pytest.mark.asyncio
    async def test_get_analysis_method(self, optimized_service):
        """Test get_analysis method exists and works"""
        
        # Should return None for non-existent analysis
        result = await optimized_service.get_analysis("non_existent")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_list_analyses_method(self, optimized_service):
        """Test list_analyses method exists and works"""
        
        result = await optimized_service.list_analyses(skip=0, limit=10)
        assert isinstance(result, list)
    
    @pytest.mark.asyncio
    async def test_delete_analysis_method(self, optimized_service):
        """Test delete_analysis method exists and works"""
        
        result = await optimized_service.delete_analysis("non_existent")
        assert result is False
    
    def test_service_initialization(self, optimized_service):
        """Test that optimized service initializes correctly"""
        
        assert optimized_service.user_id == "test_user"
        assert optimized_service.db is not None
        assert hasattr(optimized_service, 'document_service')
        assert hasattr(optimized_service, 'pii_service')


if __name__ == "__main__":
    # Run integration tests
    pytest.main([__file__, "-v", "-s"])
