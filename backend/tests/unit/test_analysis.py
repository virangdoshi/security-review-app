"""
Unit tests for analysis service
"""

import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app.models import AnalysisRequest, AnalysisResponse
from app.services.analysis_runner import run_analysis_background as _run_analysis_background


class TestAnalysisRouter:
    """Test analysis router endpoints and functions"""
    
    @pytest.fixture
    def mock_db_session(self):
        """Mock database session"""
        session = MagicMock()
        return session
    
    @pytest.fixture
    def sample_analysis_request(self):
        """Sample analysis request for testing"""
        return AnalysisRequest(
            document_id="doc123",
            analysis_type="security",
            options={"framework": "OWASP"}
        )
    
    def test_analysis_request_validation(self, sample_analysis_request):
        """Test analysis request validation"""
        # Valid request
        assert sample_analysis_request.document_id == "doc123"
        assert sample_analysis_request.analysis_type == "security"
        assert sample_analysis_request.options["framework"] == "OWASP"
    
    def test_analysis_request_invalid_document_id(self):
        """Test analysis request with invalid document ID"""
        with pytest.raises(ValueError):
            AnalysisRequest(document_id="", analysis_type="security")
        
        with pytest.raises(ValueError):
            AnalysisRequest(document_id="   ", analysis_type="security")
        
        # Test too long document ID
        long_id = "a" * 256
        with pytest.raises(ValueError):
            AnalysisRequest(document_id=long_id, analysis_type="security")
    
    def test_analysis_request_invalid_analysis_type(self):
        """Test analysis request with invalid analysis type"""
        with pytest.raises(ValueError):
            AnalysisRequest(document_id="doc123", analysis_type="")
        
        with pytest.raises(ValueError):
            AnalysisRequest(document_id="doc123", analysis_type="   ")
        
        # Test invalid analysis type
        with pytest.raises(ValueError):
            AnalysisRequest(document_id="doc123", analysis_type="invalid_type")
    
    @pytest.mark.asyncio
    async def test_run_analysis_background_success(self, mock_db_session):
        """Test successful background analysis execution"""
        analysis_id = str(uuid.uuid4())
        document_id = "doc123"
        analysis_type = "security"
        options = {"framework": "OWASP"}
        user_id = "user123"
        
        # Mock analysis service
        mock_service = AsyncMock()
        with patch('app.services.analysis_service.AnalysisService', return_value=mock_service):
            await _run_analysis_background(analysis_id, document_id, analysis_type, options, user_id)
            
            # Verify service was called
            mock_service.perform_analysis.assert_called_once_with(
                analysis_id, document_id, analysis_type, options
            )
    
    @pytest.mark.asyncio
    async def test_run_analysis_background_failure(self, mock_db_session):
        """Test background analysis failure handling"""
        analysis_id = str(uuid.uuid4())
        document_id = "doc123"
        analysis_type = "security"
        options = {"framework": "OWASP"}
        user_id = "user123"
        
        # Mock analysis service to raise exception
        mock_service = AsyncMock()
        mock_service.perform_analysis.side_effect = Exception("Analysis failed")
        
        # Mock database tables
        mock_analysis = MagicMock()
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_analysis
        
        with patch('app.services.analysis_service.AnalysisService', return_value=mock_service):
            await _run_analysis_background(analysis_id, document_id, analysis_type, options, user_id)
            
            # Verify analysis status was updated to failed
            assert mock_analysis.status == "failed"
            assert mock_analysis.findings == [{"error": "Analysis failed", "type": "system_error"}]
            mock_db_session.commit.assert_called()
    
    @pytest.mark.asyncio
    async def test_run_analysis_background_database_error(self, mock_db_session):
        """Test background analysis with database error during failure handling"""
        analysis_id = str(uuid.uuid4())
        document_id = "doc123"
        analysis_type = "security"
        options = {"framework": "OWASP"}
        user_id = "user123"
        
        # Mock analysis service to raise exception
        mock_service = AsyncMock()
        mock_service.perform_analysis.side_effect = Exception("Analysis failed")
        
        # Mock database to raise exception during failure handling
        mock_db_session.query.side_effect = Exception("Database error")
        
        with patch('app.services.analysis_service.AnalysisService', return_value=mock_service):
            # Should not raise exception, but should log error
            await _run_analysis_background(analysis_id, document_id, analysis_type, options, user_id)
            
            # Verify rollback was called
            mock_db_session.rollback.assert_called()
    
    def test_valid_analysis_types(self):
        """Test valid analysis types"""
        valid_types = ["security", "threat_modeling", "compliance", "comprehensive"]
        
        for analysis_type in valid_types:
            request = AnalysisRequest(
                document_id="doc123",
                analysis_type=analysis_type
            )
            assert request.analysis_type == analysis_type
    
    def test_invalid_analysis_types(self):
        """Test invalid analysis types"""
        invalid_types = ["invalid", "hack", "test", ""]
        
        for analysis_type in invalid_types:
            with pytest.raises(ValueError):
                AnalysisRequest(
                    document_id="doc123",
                    analysis_type=analysis_type
                )
    
    def test_analysis_response_structure(self):
        """Test analysis response structure"""
        analysis_id = str(uuid.uuid4())
        response = AnalysisResponse(
            analysis_id=analysis_id,
            document_id="doc123",
            document_title="Test Document",
            timestamp=datetime.utcnow(),
            components=[],
            threats=[],
            findings=[],
            detailed_risks=[],
            gap_analysis={"missing_information": [], "unclear_requirements": [], "security_gaps": []},
            summary={"executive_summary": "Test summary", "key_findings": [], "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "low"}, "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "non_compliant"}},
            confidence_score=0.8,
            analysis_metadata={"analysis_version": "2.1.0", "frameworks_used": ["OWASP"], "analysis_duration": 120, "reviewer_confidence": "High"},
            raw_llm_output="Test LLM output"
        )
        
        assert response.analysis_id == analysis_id
        assert response.document_id == "doc123"
        assert response.document_title == "Test Document"
        assert response.confidence_score == 0.8
        assert isinstance(response.components, list)
        assert isinstance(response.threats, list)
        assert isinstance(response.findings, list)
        assert isinstance(response.detailed_risks, list)
        assert isinstance(response.gap_analysis, dict)
        assert isinstance(response.summary, dict)
        assert isinstance(response.analysis_metadata, dict)
    
    def test_analysis_response_edge_cases(self):
        """Test analysis response edge cases"""
        # Empty response
        empty_response = AnalysisResponse(
            analysis_id=str(uuid.uuid4()),
            document_id="doc123",
            document_title="Empty Document",
            timestamp=datetime.utcnow(),
            components=[],
            threats=[],
            findings=[],
            detailed_risks=[],
            gap_analysis={},
            summary={},
            confidence_score=0.0,
            analysis_metadata={},
            raw_llm_output=""
        )
        
        assert empty_response.confidence_score == 0.0
        assert len(empty_response.components) == 0
        assert len(empty_response.threats) == 0
        assert len(empty_response.findings) == 0
        
        # Maximum confidence
        max_response = AnalysisResponse(
            analysis_id=str(uuid.uuid4()),
            document_id="doc123",
            document_title="Perfect Document",
            timestamp=datetime.utcnow(),
            components=[{"name": "test"}],
            threats=[{"type": "test"}],
            findings=[{"severity": "low"}],
            detailed_risks=[{"risk": "test"}],
            gap_analysis={"missing_information": []},
            summary={"executive_summary": "Perfect"},
            confidence_score=1.0,
            analysis_metadata={"analysis_version": "2.1.0"},
            raw_llm_output="Perfect LLM output"
        )
        
        assert max_response.confidence_score == 1.0
        assert len(max_response.components) == 1
        assert len(max_response.threats) == 1
