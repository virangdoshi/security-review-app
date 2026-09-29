"""Unit tests for analysis request/response models."""

import uuid
from datetime import datetime

import pytest
from app.models import AnalysisRequest, AnalysisResponse

VALID_ANALYSIS_TYPES = [
    "security",
    "threat_modeling",
    "compliance",
    "comprehensive",
    "security_review",
]


class TestAnalysisModels:
    def test_analysis_request_defaults(self):
        request = AnalysisRequest(document_id="doc123")
        assert request.document_id == "doc123"
        assert request.analysis_type == "security_review"
        assert request.options == {}

    def test_analysis_request_with_options(self):
        request = AnalysisRequest(
            document_id="doc123",
            analysis_type="security",
            options={"framework": "OWASP"},
        )
        assert request.analysis_type == "security"
        assert request.options["framework"] == "OWASP"

    @pytest.mark.parametrize("analysis_type", VALID_ANALYSIS_TYPES)
    def test_valid_analysis_types(self, analysis_type):
        request = AnalysisRequest(document_id="doc123", analysis_type=analysis_type)
        assert request.analysis_type == analysis_type

    def test_analysis_response_structure(self):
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
            gap_analysis={
                "missing_information": [],
                "unclear_requirements": [],
                "security_gaps": [],
            },
            summary={
                "executive_summary": "Test summary",
                "key_findings": [],
                "risk_overview": {
                    "critical_count": 0,
                    "high_count": 0,
                    "medium_count": 0,
                    "low_count": 0,
                    "overall_risk_level": "low",
                },
                "compliance_status": {
                    "compliant_areas": [],
                    "non_compliant_areas": [],
                    "overall_status": "non_compliant",
                },
            },
            confidence_score=0.8,
            analysis_metadata={
                "analysis_version": "2.1.0",
                "frameworks_used": ["OWASP"],
                "analysis_duration": 120,
                "reviewer_confidence": "High",
            },
            raw_llm_output="Test LLM output",
        )

        assert response.analysis_id == analysis_id
        assert response.confidence_score == 0.8
        assert isinstance(response.findings, list)

    def test_analysis_response_minimal(self):
        response = AnalysisResponse(
            analysis_id=str(uuid.uuid4()),
            document_id="doc123",
            document_title="Empty Document",
            timestamp=datetime.utcnow(),
            components=[],
            threats=[],
            findings=[],
            detailed_risks=[],
            gap_analysis={
                "missing_information": [],
                "unclear_requirements": [],
                "security_gaps": [],
            },
            summary={"executive_summary": ""},
            confidence_score=0.0,
            analysis_metadata={},
            raw_llm_output="",
        )
        assert response.confidence_score == 0.0
