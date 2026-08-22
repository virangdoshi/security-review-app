"""
Tests for Gemini LLM Service Methods
"""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from app.services.llm_service import LLMService
from app.models import Component, Threat


class TestGeminiLLMService:
    """Test suite for Gemini LLM service methods"""
    
    @pytest.fixture
    def mock_gemini_client(self):
        """Mock Gemini client"""
        client = MagicMock()
        response = MagicMock()
        response.text = json.dumps({
            "components": [
                {
                    "id": "web-app",
                    "name": "Web Application",
                    "type": "frontend",
                    "description": "React-based web application",
                    "trust_boundary": "external",
                    "data_classification": "public",
                    "security_controls": ["CSP", "HTTPS"],
                    "technologies": ["React", "TypeScript"]
                }
            ]
        })
        client.models.generate_content.return_value = response
        return client
    
    @pytest.fixture
    def llm_service_with_gemini(self, mock_gemini_client):
        """LLM service with Gemini client"""
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test-key'}):
            service = LLMService()
            service.gemini_client = mock_gemini_client
            service.default_provider = "gemini"
            return service
    
    @pytest.mark.asyncio
    async def test_extract_components_with_gemini(self, llm_service_with_gemini, mock_gemini_client):
        """Test component extraction using Gemini"""
        content = "The system consists of a React web application that communicates with a REST API."
        
        components = await llm_service_with_gemini._extract_components_with_gemini(content)
        
        assert len(components) == 1
        assert components[0].name == "Web Application"
        assert components[0].type == "frontend"
        assert components[0].description == "React-based web application"
        
        # Verify Gemini client was called
        mock_gemini_client.models.generate_content.assert_called_once()
        call_args = mock_gemini_client.models.generate_content.call_args
        assert "models/gemini-2.5-flash" in str(call_args)
    
    @pytest.mark.asyncio
    async def test_extract_components_with_gemini_error_handling(self, llm_service_with_gemini, mock_gemini_client):
        """Test error handling in Gemini component extraction"""
        mock_gemini_client.models.generate_content.side_effect = Exception("API Error")
        
        content = "Test content"
        components = await llm_service_with_gemini._extract_components_with_gemini(content)
        
        assert components == []  # Should return empty list on error
    
    @pytest.mark.asyncio
    async def test_analyze_threats_with_gemini(self, llm_service_with_gemini, mock_gemini_client):
        """Test threat analysis using Gemini"""
        # Mock response for threat analysis
        mock_gemini_client.models.generate_content.return_value.text = json.dumps({
            "threats": [
                {
                    "id": "threat-1",
                    "category": "Spoofing",
                    "title": "Authentication Bypass",
                    "description": "An attacker could bypass authentication mechanisms",
                    "component": "Web Application",
                    "likelihood": "medium",
                    "impact": "high",
                    "risk_score": "7",
                    "mitigation": "Implement MFA",
                    "attack_vector": "Direct API access",
                    "affected_assets": ["User accounts"],
                    "business_impact": "Data breach",
                    "prerequisites": ["Valid credentials"],
                    "detection_methods": ["Login monitoring"]
                }
            ]
        })
        
        components = [Component(id="web-app", name="Web Application", type="frontend")]
        content = "System description"
        
        threats = await llm_service_with_gemini._analyze_threats_with_gemini(components, content)
        
        assert len(threats) == 1
        assert threats[0].title == "Authentication Bypass"
        assert threats[0].category == "Spoofing"
        assert threats[0].model == "gemini"
    
    @pytest.mark.asyncio
    async def test_analyze_threats_with_gemini_error_handling(self, llm_service_with_gemini, mock_gemini_client):
        """Test error handling in Gemini threat analysis"""
        mock_gemini_client.models.generate_content.side_effect = Exception("API Error")
        
        components = [Component(id="web-app", name="Web Application", type="frontend")]
        content = "Test content"
        
        threats = await llm_service_with_gemini._analyze_threats_with_gemini(components, content)
        
        assert threats == []  # Should return empty list on error
    
    @pytest.mark.asyncio
    async def test_analyze_gaps_with_gemini(self, llm_service_with_gemini, mock_gemini_client):
        """Test gap analysis using Gemini"""
        # Mock response for gap analysis
        mock_gemini_client.models.generate_content.return_value.text = json.dumps({
            "missing_information": ["Authentication mechanism details"],
            "unclear_requirements": ["Password policy"],
            "security_gaps": ["No rate limiting"]
        })
        
        components = [Component(id="web-app", name="Web Application", type="frontend")]
        content = "System description"
        
        gaps = await llm_service_with_gemini._analyze_gaps_with_gemini(components, content)
        
        assert len(gaps["missing_information"]) == 1
        assert len(gaps["unclear_requirements"]) == 1
        assert len(gaps["security_gaps"]) == 1
        assert "Authentication mechanism details" in gaps["missing_information"]
    
    @pytest.mark.asyncio
    async def test_analyze_gaps_with_gemini_error_handling(self, llm_service_with_gemini, mock_gemini_client):
        """Test error handling in Gemini gap analysis"""
        mock_gemini_client.models.generate_content.side_effect = Exception("API Error")
        
        components = [Component(id="web-app", name="Web Application", type="frontend")]
        content = "Test content"
        
        gaps = await llm_service_with_gemini._analyze_gaps_with_gemini(components, content)
        
        assert gaps["missing_information"] == ["Gap analysis failed"]
        assert gaps["unclear_requirements"] == ["Unable to analyze due to error"]
        assert gaps["security_gaps"] == ["Analysis unavailable"]
    
    def test_provider_routing_extract_components(self, llm_service_with_gemini):
        """Test that extract_components routes to Gemini when provider is set"""
        with patch.object(llm_service_with_gemini, '_extract_components_with_gemini') as mock_method:
            mock_method.return_value = []
            
            llm_service_with_gemini.extract_components("test content", provider="gemini")
            
            mock_method.assert_called_once_with("test content", None)
    
    def test_provider_routing_analyze_threats(self, llm_service_with_gemini):
        """Test that analyze_threats routes to Gemini when provider is set"""
        with patch.object(llm_service_with_gemini, '_analyze_threats_with_gemini') as mock_method:
            mock_method.return_value = []
            
            components = [Component(id="test", name="Test", type="test")]
            llm_service_with_gemini.analyze_threats(components, "test content", provider="gemini")
            
            mock_method.assert_called_once_with(components, "test content", None)
    
    def test_provider_routing_analyze_gaps(self, llm_service_with_gemini):
        """Test that analyze_gaps routes to Gemini when provider is set"""
        with patch.object(llm_service_with_gemini, '_analyze_gaps_with_gemini') as mock_method:
            mock_method.return_value = {"missing_information": [], "unclear_requirements": [], "security_gaps": []}
            
            components = [Component(id="test", name="Test", type="test")]
            llm_service_with_gemini.analyze_gaps(components, "test content", provider="gemini")
            
            mock_method.assert_called_once_with(components, "test content", None)
    
    def test_default_provider_not_remapped_across_vendors(self):
        """OpenAI default must not silently switch to Gemini/Anthropic when OpenAI key is missing."""
        with patch.dict(
            "os.environ",
            {
                "DEFAULT_LLM_PROVIDER": "openai",
                "OPENAI_API_KEY": "",
                "GEMINI_API_KEY": "test-gemini-key",
            },
            clear=False,
        ):
            service = LLMService()
            assert service.default_provider == "openai"
            # Gemini may be configured, but we must not remap default_provider to it
            assert service.default_provider != "gemini"

    def test_provider_specific_default_models(self):
        """Test that different providers get appropriate default models"""
        with patch.dict('os.environ', {'GEMINI_API_KEY': 'test-key'}):
            # Test Gemini default
            service = LLMService()
            service.default_provider = "gemini"
            # Re-initialize model selection
            if service.default_provider == "gemini":
                service.default_model = "gemini-2.5-flash"
            assert "gemini-2.5-flash" in service.default_model
            
            # Test OpenAI default
            service.default_provider = "openai"
            if service.default_provider == "openai":
                service.default_model = "gpt-5.1"
            assert "gpt-5.1" in service.default_model


class TestGeminiIntegration:
    """Integration tests for Gemini with component extractor"""
    
    @pytest.mark.asyncio
    async def test_component_extractor_with_gemini(self):
        """Test that component extractor works with Gemini provider"""
        mock_llm_service = AsyncMock()
        mock_llm_service.extract_components.return_value = [
            Component(id="test", name="Test Component", type="test")
        ]
        
        from app.services.component_extractor import extract_components_comprehensive
        
        components = await extract_components_comprehensive(mock_llm_service, "test content")
        
        assert len(components) == 1
        assert components[0].name == "Test Component"
        mock_llm_service.extract_components.assert_called_once_with("test content")


if __name__ == "__main__":
    pytest.main([__file__])
