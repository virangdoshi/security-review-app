from __future__ import annotations

import asyncio

from app.models import Finding
from app.services.analysis_service import AnalysisService
from app.services.review import chunk_document, run_review_post_processing


class _Component:
    def __init__(self, cid: str, name: str) -> None:
        self.id = cid
        self.name = name


def test_pipeline_accepts_finding_model_objects() -> None:
    chunks = chunk_document(
        "Shared admin credential is used by the auth service.",
        doc_id="resilience-doc",
    )
    findings = [
        Finding(
            id="f-model-1",
            title="Shared admin credential",
            description="Authentication service uses a shared admin credential.",
            severity="high",
            priority="P1",
            source_type="internal_mandatory",
            affected_components=["Auth Service"],
            evidence="shared admin credential",
        )
    ]
    components = [_Component("auth_service", "Auth Service")]

    processed, metrics = asyncio.run(
        run_review_post_processing(
            findings=findings,
            components=components,
            chunks=chunks,
            llm_service=None,
            verifier_use_llm=False,
        )
    )

    assert metrics.findings_in == 1
    assert metrics.findings_out == 1
    assert metrics.verifier.get("checked") == 1
    assert processed and processed[0].get("id") == "f-model-1"


def test_pipeline_handles_none_low_confidence_reasons() -> None:
    chunks = chunk_document(
        "Admin dashboard does not explicitly mention MFA in this design excerpt.",
        doc_id="resilience-doc-2",
    )
    findings = [
        {
            "id": "f-none-reasons",
            "title": "Missing MFA on admin dashboard",
            "description": "Design does not mention MFA on the admin dashboard.",
            "severity": "medium",
            "priority": "P2",
            "source_type": "internal_mandatory",
            "affected_components": ["Admin Dashboard"],
            "low_confidence_reasons": None,
        }
    ]
    components = [_Component("admin_dashboard", "Admin Dashboard")]

    processed, _metrics = asyncio.run(
        run_review_post_processing(
            findings=findings,
            components=components,
            chunks=chunks,
            llm_service=None,
            verifier_use_llm=False,
        )
    )

    assert processed and processed[0].get("low_confidence") is True
    reasons = processed[0].get("low_confidence_reasons")
    assert isinstance(reasons, list)
    assert reasons  # should contain at least one machine explanation


def test_pipeline_reports_unparseable_findings_metric() -> None:
    chunks = chunk_document("Simple architecture text.", doc_id="resilience-doc-3")
    findings = [
        {
            "id": "ok-finding",
            "title": "Example",
            "description": "Example finding",
            "severity": "low",
            "priority": "P3",
            "source_type": "internal_mandatory",
            "affected_components": [],
        },
        "this is not a finding object",
    ]

    processed, metrics = asyncio.run(
        run_review_post_processing(
            findings=findings,
            components=[],
            chunks=chunks,
            llm_service=None,
            verifier_use_llm=False,
        )
    )

    assert metrics.findings_in == 2
    assert metrics.findings_unparseable_dropped == 1
    assert len(processed) == 1


def test_non_document_content_detector_blocks_login_pages() -> None:
    assert AnalysisService._looks_like_non_document_content(
        "Log in with Atlassian account. JavaScript is disabled."
    )
    assert AnalysisService._looks_like_non_document_content("short placeholder")
    assert not AnalysisService._looks_like_non_document_content(
        "This design document describes services, auth boundaries, encrypted "
        "data flows, threat model assumptions, API gateways, and trust boundaries "
        "across internal and external actors. " * 4
    )
