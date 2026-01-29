"""
Test suite for One-Shot LLM Optimization

Tests the optimized analysis service to ensure:
- Single LLM call instead of multiple calls
- Comprehensive analysis results
- Performance improvements
- Error handling and fallbacks
"""

import asyncio
import json
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from app.database import SessionLocal, get_db
from app.models import AnalysisResponse, Component, Finding, Priority, SourceType, Threat
from app.services.optimized_analysis_service import OptimizedAnalysisService
from app.services.optimized_llm_service import OptimizedLLMService


class TestOneShotOptimization:
    """Test suite for one-shot LLM optimization"""
    
    @pytest.fixture
    def db_session(self):
        """Create test database session"""
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    
    @pytest.fixture
    def optimized_service(self, db_session):
        """Create optimized analysis service for testing"""
        return OptimizedAnalysisService(db_session, user_id="test_user")
    
    @pytest.fixture
    def mock_llm_response(self):
        """Mock comprehensive LLM response"""
        return {
            "components": [
                {
                    "id": "comp_1",
                    "name": "Web Application",
                    "type": "frontend",
                    "description": "React-based web application",
                    "trust_boundary": "external",
                    "technologies": ["React", "TypeScript"],
                    "data_classification": "public"
                }
            ],
            "threats": [
                {
                    "id": "threat_1",
                    "category": "Spoofing",
                    "title": "Authentication Bypass",
                    "description": "Attacker could bypass authentication mechanisms",
                    "component": "Web Application",
                    "likelihood": "medium",
                    "impact": "high",
                    "risk_score": 7.5,
                    "mitigation": "Implement multi-factor authentication",
                    "attack_vector": "Credential stuffing attack",
                    "cwe_ids": ["CWE-287"],
                    "mitre_techniques": ["T1110"]
                }
            ],
            "findings": [
                {
                    "id": "finding_1",
                    "title": "Missing Authentication",
                    "description": "Application lacks proper authentication controls",
                    "severity": "critical",
                    "priority": "P0",
                    "component": "Web Application",
                    "recommendation": "Implement authentication mechanism",
                    "evidence": "No auth endpoints found in API documentation",
                    "owasp_category": "A07:2021 - Identification and Authentication Failures",
                    "cwe_ids": ["CWE-287"],
                    "cvss_score": 9.8
                }
            ],
            "document_summary": {
                "purpose": "Web application security assessment",
                "scope": "Frontend application analysis",
                "key_components": ["Web Application"],
                "data_flows": ["User to Application"],
                "trust_boundaries": ["External"],
                "existing_controls": ["HTTPS"],
                "security_posture": "weak"
            }
        }
    
    @pytest.mark.asyncio
    async def test_one_shot_analysis_performance(self, optimized_service, mock_llm_response):
        """Test that one-shot analysis uses single LLM call"""
        
        with patch.object(optimized_service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
            mock_analysis.return_value = {
                "components": [Component(**comp) for comp in mock_llm_response["components"]],
                "threats": [Threat(**threat) for threat in mock_llm_response["threats"]],
                "findings": [Finding(**finding) for finding in mock_llm_response["findings"]],
                "document_summary": mock_llm_response["document_summary"],
                "analysis_metadata": {
                    "analysis_type": "one_shot_optimized",
                    "llm_calls_required": 1,
                    "llm_calls_saved": 3
                },
                "raw_output": json.dumps(mock_llm_response)
            }
            
            # Mock document service
            with patch.object(optimized_service.document_service, 'get_document_content') as mock_content:
                mock_content.return_value = "Test document content"
                
                # Mock PII service
                with patch.object(optimized_service.pii_service, 'redact_pii') as mock_pii:
                    mock_pii.return_value = "Redacted content"
                    
                    # Mock context collection
                    with patch.object(optimized_service, '_collect_minimal_context') as mock_context:
                        mock_context.return_value = []
                        
                        # Perform analysis
                        result = await optimized_service.perform_analysis(
                            "test_analysis_id", 
                            "test_document_id", 
                            "security"
                        )
            
            # Verify single LLM call
            assert mock_analysis.call_count == 1
            assert result.analysis_metadata["llm_calls_required"] == 1
            assert result.analysis_metadata["llm_calls_saved"] == 3
            assert result.analysis_metadata["optimization"] == "one_shot_llm"
    
    @pytest.mark.asyncio
    async def test_comprehensive_analysis_results(self, optimized_service, mock_llm_response):
        """Test that one-shot analysis produces comprehensive results"""
        
        with patch.object(optimized_service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
            mock_analysis.return_value = {
                "components": [Component(**comp) for comp in mock_llm_response["components"]],
                "threats": [Threat(**threat) for threat in mock_llm_response["threats"]],
                "findings": [Finding(**finding) for finding in mock_llm_response["findings"]],
                "document_summary": mock_llm_response["document_summary"],
                "analysis_metadata": {"analysis_type": "one_shot_optimized"},
                "raw_output": json.dumps(mock_llm_response)
            }
            
            # Mock dependencies
            with patch.object(optimized_service.document_service, 'get_document_content') as mock_content:
                mock_content.return_value = "Test document content"
                
                with patch.object(optimized_service.pii_service, 'redact_pii') as mock_pii:
                    mock_pii.return_value = "Redacted content"
                    
                    with patch.object(optimized_service, '_collect_minimal_context') as mock_context:
                        mock_context.return_value = []
                        
                        result = await optimized_service.perform_analysis(
                            "test_analysis_id", 
                            "test_document_id", 
                            "security"
                        )
            
            # Verify comprehensive results
            assert len(result.components) == 1
            assert len(result.threats) == 1
            assert len(result.findings) == 1
            assert result.document_summary is not None
            assert result.summary is not None
            assert result.confidence_score > 0
    
    @pytest.mark.asyncio
    async def test_error_handling_empty_response(self, optimized_service):
        """Test error handling for empty LLM responses"""
        
        with patch.object(optimized_service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
            mock_analysis.return_value = {
                "components": [],
                "threats": [],
                "findings": [],
                "document_summary": {},
                "analysis_metadata": {"error": "Empty response"},
                "raw_output": ""
            }
            
            # Mock dependencies
            with patch.object(optimized_service.document_service, 'get_document_content') as mock_content:
                mock_content.return_value = "Test document content"
                
                with patch.object(optimized_service.pii_service, 'redact_pii') as mock_pii:
                    mock_pii.return_value = "Redacted content"
                    
                    with patch.object(optimized_service, '_collect_minimal_context') as mock_context:
                        mock_context.return_value = []
                        
                        result = await optimized_service.perform_analysis(
                            "test_analysis_id", 
                            "test_document_id", 
                            "security"
                        )
            
            # Verify error handling
            assert result.status == "completed"  # Still completes with error findings
            assert len(result.findings) >= 1  # Should have error finding
            assert "temporarily unavailable" in result.findings[0].title.lower()
    
    @pytest.mark.asyncio
    async def test_context_optimization(self, optimized_service):
        """Test that context collection is optimized for token efficiency"""
        
        with patch('app.services.optimized_analysis_service.IntegrationsManager') as mock_manager:
            mock_manager_instance = MagicMock()
            mock_manager.return_value = mock_manager_instance
            
            # Mock search results
            mock_doc = MagicMock()
            mock_doc.title = "OWASP Top 10"
            mock_doc.content = "Security requirements content"
            mock_doc.source_type = "external_asvs"
            mock_doc.source_url = "https://owasp.org"
            mock_doc.security_relevance = 0.9
            
            mock_manager_instance.search_all.return_value = [mock_doc] * 10  # 10 results
            
            context_chunks = await optimized_service._collect_minimal_context()
            
            # Verify context is limited to top 8
            assert len(context_chunks) <= 8
            assert all(chunk['content'] <= 400 for chunk in context_chunks)  # Content limited
    
    @pytest.mark.asyncio
    async def test_crud_operations(self, optimized_service, db_session):
        """Test CRUD operations work with optimized service"""
        
        # Test get_analysis (should return None for non-existent)
        result = await optimized_service.get_analysis("non_existent_id")
        assert result is None
        
        # Test list_analyses
        analyses = await optimized_service.list_analyses(skip=0, limit=10)
        assert isinstance(analyses, list)
        
        # Test delete_analysis (should return False for non-existent)
        result = await optimized_service.delete_analysis("non_existent_id")
        assert result is False
    
    @pytest.mark.asyncio
    async def test_image_analysis_integration(self, optimized_service, mock_llm_response):
        """Test that image analysis integrates properly with one-shot optimization"""
        
        # Mock vector service with image analysis
        mock_vector_service = MagicMock()
        mock_vector_service.image_processor_available = True
        mock_vector_service.process_images_from_content.return_value = {
            "images_processed": 2,
            "security_relevant_images": 1,
            "image_findings": ["Sensitive data in image"]
        }
        
        optimized_service.vector_service = mock_vector_service
        optimized_service.image_analysis_enabled = True
        
        with patch.object(optimized_service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
            mock_analysis.return_value = {
                "components": [Component(**comp) for comp in mock_llm_response["components"]],
                "threats": [Threat(**threat) for threat in mock_llm_response["threats"]],
                "findings": [Finding(**finding) for finding in mock_llm_response["findings"]],
                "document_summary": mock_llm_response["document_summary"],
                "analysis_metadata": {"analysis_type": "one_shot_optimized"},
                "raw_output": json.dumps(mock_llm_response)
            }
            
            # Mock dependencies
            with patch.object(optimized_service.document_service, 'get_document_content') as mock_content:
                mock_content.return_value = "Test document content with images"
                
                with patch.object(optimized_service.pii_service, 'redact_pii') as mock_pii:
                    mock_pii.return_value = "Redacted content"
                    
                    with patch.object(optimized_service, '_collect_minimal_context') as mock_context:
                        mock_context.return_value = []
                        
                        result = await optimized_service.perform_analysis(
                            "test_analysis_id", 
                            "test_document_id", 
                            "security"
                        )
            
            # Verify image analysis integration
            assert result.analysis_metadata["image_analysis"]["images_processed"] == 2
            assert result.analysis_metadata["image_analysis"]["security_relevant_images"] == 1
            # Should have additional image-based finding
            assert len(result.findings) > len(mock_llm_response["findings"])
    
    @pytest.mark.asyncio
    async def test_performance_metrics(self, optimized_service, mock_llm_response):
        """Test that performance metrics are properly tracked"""
        
        with patch.object(optimized_service.optimized_llm_service, 'perform_comprehensive_analysis') as mock_analysis:
            mock_analysis.return_value = {
                "components": [Component(**comp) for comp in mock_llm_response["components"]],
                "threats": [Threat(**threat) for threat in mock_llm_response["threats"]],
                "findings": [Finding(**finding) for finding in mock_llm_response["findings"]],
                "document_summary": mock_llm_response["document_summary"],
                "analysis_metadata": {
                    "analysis_type": "one_shot_optimized",
                    "llm_calls_required": 1,
                    "llm_calls_saved": 3
                },
                "raw_output": json.dumps(mock_llm_response)
            }
            
            # Mock dependencies
            with patch.object(optimized_service.document_service, 'get_document_content') as mock_content:
                mock_content.return_value = "Test document content"
                
                with patch.object(optimized_service.pii_service, 'redact_pii') as mock_pii:
                    mock_pii.return_value = "Redacted content"
                    
                    with patch.object(optimized_service, '_collect_minimal_context') as mock_context:
                        mock_context.return_value = []
                        
                        start_time = datetime.utcnow()
                        result = await optimized_service.perform_analysis(
                            "test_analysis_id", 
                            "test_document_id", 
                            "security"
                        )
                        end_time = datetime.utcnow()
            
            # Verify performance metrics
            assert result.analysis_metadata["llm_calls_required"] == 1
            assert result.analysis_metadata["llm_calls_saved"] == 3
            assert "optimization" in result.analysis_metadata
            assert result.analysis_metadata["optimization"] == "one_shot_llm"
            
            # Verify analysis completed in reasonable time (should be fast with one call)
            duration = (end_time - start_time).total_seconds()
            assert duration < 30  # Should complete within 30 seconds


class TestOptimizedLLMService:
    """Test suite for OptimizedLLMService"""
    
    @pytest.fixture
    def mock_llm_service(self):
        """Mock LLM service"""
        mock_service = MagicMock()
        mock_service.openai_client = MagicMock()
        return mock_service
    
    @pytest.fixture
    def optimized_llm_service(self, mock_llm_service):
        """Create optimized LLM service for testing"""
        return OptimizedLLMService(mock_llm_service)
    
    @pytest.mark.asyncio
    async def test_perform_comprehensive_analysis(self, optimized_llm_service, mock_llm_service, mock_llm_response):
        """Test comprehensive analysis method"""
        
        # Mock OpenAI response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(mock_llm_response)
        
        mock_llm_service.openai_client.chat.completions.create.return_value = mock_response
        
        result = await optimized_llm_service.perform_comprehensive_analysis(
            content="Test document content",
            user_id="test_user",
            context_chunks=[]
        )
        
        # Verify comprehensive results
        assert len(result["components"]) == 1
        assert len(result["threats"]) == 1
        assert len(result["findings"]) == 1
        assert "document_summary" in result
        assert "analysis_metadata" in result
        
        # Verify single API call was made
        assert mock_llm_service.openai_client.chat.completions.create.call_count == 1
        
        # Verify correct parameters
        call_args = mock_llm_service.openai_client.chat.completions.create.call_args
        assert call_args[1]["model"] == "gpt-4o"
        assert call_args[1]["response_format"]["type"] == "json_object"
        assert call_args[1]["max_completion_tokens"] == 8000
    
    @pytest.mark.asyncio
    async def test_context_chunk_formatting(self, optimized_llm_service, mock_llm_service):
        """Test that context chunks are properly formatted"""
        
        context_chunks = [
            {
                "source_type": "OWASP",
                "title": "Security Guide",
                "content": "This is security content that should be limited in length for token efficiency",
                "relevance": 0.9
            }
        ]
        
        # Mock OpenAI response
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"components": [], "threats": [], "findings": [], "document_summary": {}}'
        
        mock_llm_service.openai_client.chat.completions.create.return_value = mock_response
        
        await optimized_llm_service.perform_comprehensive_analysis(
            content="Test content",
            user_id="test_user",
            context_chunks=context_chunks
        )
        
        # Verify context was included in prompt
        call_args = mock_llm_service.openai_client.chat.completions.create.call_args
        user_prompt = call_args[1]["messages"][1]["content"]
        
        assert "SECURITY CONTEXT" in user_prompt
        assert "OWASP" in user_prompt
        assert "Security Guide" in user_prompt


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
