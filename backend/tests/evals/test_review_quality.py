"""
Golden eval set + regression harness for the security review pipeline.

The harness runs the deterministic :func:`run_review_post_processing`
stage over a canned analyzer output (``*.stub_llm.json``) and compares
the resulting findings to an expected set (``*.expected.json``).

Why a stub instead of live LLM calls:
    - Regression tests need to be deterministic, offline, and fast.
    - The stub captures the *shape* a well-behaved analyzer must produce
      (evidence_citations, severity_factors, framework categories). When
      we change the pipeline we want to exercise dedup / verifier /
      mitigation / validation; we do NOT want to measure LLM flakiness.
    - Live-LLM integration tests can be added as a separate suite and
      invoked nightly; this one is for every PR.

Adding a new case:
    1. Drop a ``<case>.md`` (the PRD), ``<case>.stub_llm.json`` (canned
       analyzer output), and ``<case>.expected.json`` (golden) into
       ``golden/``.
    2. The :func:`test_review_quality_per_case` parametrization picks it
       up automatically.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import pytest

from app.services.review import (
    chunk_document,
    run_review_post_processing,
)


GOLDEN_DIR = Path(__file__).parent / "golden"


def _discover_cases() -> List[Tuple[str, Path, Path, Path]]:
    cases: List[Tuple[str, Path, Path, Path]] = []
    for expected in sorted(GOLDEN_DIR.glob("*.expected.json")):
        case = expected.name.replace(".expected.json", "")
        prd = GOLDEN_DIR / f"{case}.md"
        stub = GOLDEN_DIR / f"{case}.stub_llm.json"
        if prd.exists() and stub.exists():
            cases.append((case, prd, stub, expected))
    return cases


def _severity_rank(severity: str) -> int:
    return {"critical": 4, "high": 3, "medium": 2, "low": 1}.get(
        str(severity or "").lower(), 0
    )


def _finding_matches_expected(
    finding: Dict[str, Any], expected: Dict[str, Any]
) -> bool:
    """Soft match: any expected key phrase appears in title or description,
    severity is at least the minimum, and the component matches by name."""
    haystack = " ".join(
        [str(finding.get("title", "") or ""), str(finding.get("description", "") or "")]
    ).lower()
    phrases = [p.lower() for p in expected.get("must_include_any", [])]
    if phrases and not any(p in haystack for p in phrases):
        return False

    sev_min = expected.get("severity_min")
    if sev_min and _severity_rank(finding.get("severity")) < _severity_rank(sev_min):
        return False

    comp_expected = expected.get("component")
    if comp_expected:
        comps = finding.get("affected_components") or []
        if isinstance(comps, str):
            comps = [comps]
        if not any(comp_expected.lower() == str(c).lower() for c in comps):
            return False
    return True


def _score(
    findings: List[Dict[str, Any]],
    expected: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute precision / recall / per-expected matches.

    ``low_confidence`` findings are excluded from the precision
    denominator. They are the pipeline's quarantine bin: the verifier
    couldn't confirm them, so they are not presented as full-strength
    findings and should not be scored as false positives.
    """
    confident = [f for f in findings if not f.get("low_confidence")]

    matched_expected: List[int] = []
    matched_findings: set = set()

    for i, exp in enumerate(expected):
        hit = None
        for j, f in enumerate(confident):
            if j in matched_findings:
                continue
            if _finding_matches_expected(f, exp):
                hit = j
                break
        if hit is not None:
            matched_expected.append(i)
            matched_findings.add(hit)

    true_positives = len(matched_expected)
    precision = true_positives / len(confident) if confident else 0.0
    recall = true_positives / len(expected) if expected else 1.0
    unmatched_expected = [
        expected[i] for i in range(len(expected)) if i not in set(matched_expected)
    ]
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "true_positives": true_positives,
        "expected_total": len(expected),
        "findings_confident": len(confident),
        "findings_quarantined": len(findings) - len(confident),
        "unmatched_expected": unmatched_expected,
    }


@pytest.mark.parametrize("case", _discover_cases(), ids=[c[0] for c in _discover_cases()])
def test_review_quality_per_case(case: Tuple[str, Path, Path, Path]) -> None:
    name, prd_path, stub_path, expected_path = case
    prd = prd_path.read_text(encoding="utf-8")
    stub = json.loads(stub_path.read_text(encoding="utf-8"))
    expected_doc = json.loads(expected_path.read_text(encoding="utf-8"))
    expected_findings = expected_doc["expected_findings"]
    thresholds = expected_doc["quality_thresholds"]

    chunks = chunk_document(prd, doc_id=expected_doc.get("doc_id", name))
    components = expected_doc.get("components", [])

    processed, metrics = asyncio.run(
        run_review_post_processing(
            findings=stub["findings"],
            components=components,
            chunks=chunks,
            llm_service=None,  # verifier runs in no-LLM mode
            verifier_use_llm=False,
        )
    )

    score = _score(processed, expected_findings)

    # Assertion 1: precision / recall gates.
    assert score["precision"] >= thresholds["precision"], (
        f"{name}: precision {score['precision']} < threshold "
        f"{thresholds['precision']}. Findings: {[f.get('title') for f in processed]}"
    )
    assert score["recall"] >= thresholds["recall"], (
        f"{name}: recall {score['recall']} < threshold "
        f"{thresholds['recall']}. Missing: {score['unmatched_expected']}"
    )

    # Assertion 2: weakness-family coverage.
    covered = {f.get("weakness_family") for f in processed if f.get("weakness_family")}
    for family in thresholds.get("coverage_families", []):
        assert family in covered, (
            f"{name}: weakness_family '{family}' not covered. "
            f"Covered families: {sorted(covered)}"
        )

    # Assertion 3: every kept finding has a mitigation id and a prompt version.
    missing_mitigation = [f.get("title") for f in processed if not f.get("mitigation_id")]
    missing_version = [f.get("title") for f in processed if not f.get("prompt_version")]
    assert not missing_mitigation, (
        f"{name}: findings missing mitigation_id: {missing_mitigation}"
    )
    assert not missing_version, (
        f"{name}: findings missing prompt_version: {missing_version}"
    )

    # Assertion 4: verifier dropped the fabricated finding.
    assert all(
        "this quote does not appear" not in str(f.get("description", ""))
        for f in processed
    ), f"{name}: verifier should have dropped the fabricated finding"

    # Record pipeline metrics in the test output for visibility.
    print(
        f"\n[eval:{name}] precision={score['precision']} recall={score['recall']} "
        f"tp={score['true_positives']}/{score['expected_total']} "
        f"confident={score['findings_confident']} quarantined={score['findings_quarantined']} "
        f"findings_in={metrics.findings_in} findings_out={metrics.findings_out} "
        f"dedup_merged={metrics.dedup_merged} verifier={metrics.verifier}"
    )


def test_review_quality_case_discovery() -> None:
    """Sanity check that we actually ship at least one case."""
    cases = _discover_cases()
    assert cases, "No golden cases found under backend/tests/evals/golden/"
