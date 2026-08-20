"""Unit tests for analysis findings in Pinecone (Option B)."""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.vector_service import VectorService


class TestAnalysisFindingsPinecone:
    """Verify VectorService stores/removes analysis findings in Pinecone."""

    def test_finding_meta_from_object(self):
        """_finding_meta extracts metadata from a Finding-like object."""
        vs = VectorService()
        class F:
            id = "f1"
            title = "Insecure API"
            description = "The API does not validate input."
            severity = "high"
            priority = "P1"
            recommendation = "Add validation"
            component = "AuthService"
            source_type = "external_recommended"
        text, vector_id, meta = vs._finding_meta(F(), "aid-1", "doc-1")
        assert "aid-1" in vector_id and "f1" in vector_id
        assert meta["analysis_id"] == "aid-1"
        assert meta["document_id"] == "doc-1"
        assert meta["finding_id"] == "f1"
        assert meta["title"] == "Insecure API"
        assert meta["description"] == "The API does not validate input."
        assert meta["severity"] == "high"

    def test_finding_meta_from_dict(self):
        """_finding_meta extracts metadata from a dict (e.g. from DB)."""
        vs = VectorService()
        d = {
            "id": "f2",
            "title": "T2",
            "description": "D2",
            "severity": "medium",
            "priority": "P2",
            "recommendation": "",
            "component": "",
            "source_type": "internal_mandatory",
        }
        text, vector_id, meta = vs._finding_meta(d, "aid-2", "doc-2")
        assert meta["finding_id"] == "f2"
        assert meta["source_type"] == "internal_mandatory"

    def test_upsert_analysis_findings_calls_index_upsert(self):
        """upsert_analysis_findings calls index.upsert with namespace analysis_findings."""
        mock_index = MagicMock()
        with patch.object(VectorService, "create_embeddings", new_callable=AsyncMock, return_value=[[0.1] * 1536]):
            vs = VectorService()
            vs.enabled = True
            vs.index = mock_index
            findings = [
                {"id": "f1", "title": "F1", "description": "D1", "severity": "high", "priority": "P1",
                 "recommendation": "", "component": "", "source_type": "external"},
            ]
            result = asyncio.run(vs.upsert_analysis_findings("aid-1", "doc-1", findings))
            assert result is True
            mock_index.upsert.assert_called_once()
            call_kw = mock_index.upsert.call_args[1]
            assert call_kw["namespace"] == "analysis_findings"
            vectors = call_kw["vectors"]
            assert len(vectors) == 1
            assert vectors[0]["id"] == "aid-1_finding_f1"
            assert vectors[0]["metadata"]["analysis_id"] == "aid-1"
            assert vectors[0]["metadata"]["title"] == "F1"

    def test_delete_analysis_findings_calls_index_delete(self):
        """delete_analysis_findings calls index.delete with filter on analysis_id."""
        mock_index = MagicMock()
        vs = VectorService()
        vs.enabled = True
        vs.index = mock_index
        result = asyncio.run(vs.delete_analysis_findings("aid-123"))
        assert result is True
        mock_index.delete.assert_called_once_with(
            namespace="analysis_findings",
            filter={"analysis_id": {"$eq": "aid-123"}},
        )

    def test_upsert_analysis_findings_empty_returns_true(self):
        """upsert_analysis_findings with no findings returns True without calling index."""
        mock_index = MagicMock()
        vs = VectorService()
        vs.enabled = True
        vs.index = mock_index
        result = asyncio.run(vs.upsert_analysis_findings("aid-1", "doc-1", []))
        assert result is True
        mock_index.upsert.assert_not_called()
