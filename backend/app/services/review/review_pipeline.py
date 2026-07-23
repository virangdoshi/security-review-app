"""
Deterministic post-processing of analyzer output.

Sits between the LLM analyzer and the database, running every finding
through a predictable sequence:

    1. Resolve ``affected_components`` → real component ids (quarantine on miss).
    2. Compute deterministic severity from elicited factors.
    3. Attach the canonical issue key.
    4. Dedup across frameworks.
    5. Verify evidence (fast path + optional LLM).
    6. Attach mitigation ids from the catalog.
    7. Emit pipeline metrics.

By default the pipeline is **non-destructive**: findings that fail
component resolution or evidence verification are marked
``low_confidence=True`` (plus a reason) but remain visible. Strict mode,
which drops critical/high findings that can't be substantiated, is
opt-in via ``SECURITY_REVIEW_STRICT=true``.

The pipeline is idempotent and LLM-independent except for the optional
verifier step. It can run on analyzer output from any canonical analyzer
(hybrid, optimized, comprehensive) as long as the output is a dict
containing ``all_findings`` / ``all_threats`` / ``comprehensive_analysis``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence

from app.logging_config import get_logger
from app.services.review.evidence_verifier import VerifierStats, verify_findings
from app.services.review.finding_dedup import (
    canonical_issue_key,
    dedup_findings,
)
from app.services.review.finding_validation import validate_affected_components
from app.services.review.mitigation_catalog import (
    MITIGATION_CATALOG_VERSION,
    pick_mitigation_for,
)
from app.services.review.prompt_versions import get_prompt_version
from app.services.review.severity_scoring import (
    SEVERITY_FACTOR_FIELDS,
    compute_severity,
)
from app.services.review.text_chunking import Chunk

logger = get_logger(__name__)

def _finding_to_dict(f: Any) -> Optional[Dict[str, Any]]:
    """Normalize finding payloads to plain dicts for deterministic processing."""
    if isinstance(f, dict):
        return dict(f)
    if hasattr(f, "model_dump"):
        try:
            out = f.model_dump()
            return out if isinstance(out, dict) else None
        except Exception:
            return None
    if hasattr(f, "dict"):
        try:
            out = f.dict()
            return out if isinstance(out, dict) else None
        except Exception:
            return None
    return None


def _strict_mode_enabled() -> bool:
    return os.getenv("SECURITY_REVIEW_STRICT", "false").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def _append_low_confidence_reason(finding: Dict[str, Any], reason: str) -> None:
    reasons = finding.get("low_confidence_reasons")
    if not isinstance(reasons, list):
        reasons = []
        finding["low_confidence_reasons"] = reasons
    if reason not in reasons:
        reasons.append(reason)


@dataclass
class PipelineMetrics:
    findings_in: int = 0
    findings_out: int = 0
    findings_unparseable_dropped: int = 0
    unresolved_components_dropped: int = 0
    unresolved_components_quarantined: int = 0
    low_confidence_components_flagged: int = 0
    dedup_merged: int = 0
    mitigations_attached: int = 0
    severity_recomputed: int = 0
    strict_mode: bool = False
    verifier: Dict[str, Any] = field(default_factory=dict)
    prompt_versions: Dict[str, str] = field(default_factory=dict)
    mitigation_catalog_version: str = MITIGATION_CATALOG_VERSION

    def as_dict(self) -> Dict[str, Any]:
        return {
            "findings_in": self.findings_in,
            "findings_out": self.findings_out,
            "findings_unparseable_dropped": self.findings_unparseable_dropped,
            "unresolved_components_dropped": self.unresolved_components_dropped,
            "unresolved_components_quarantined": self.unresolved_components_quarantined,
            "low_confidence_components_flagged": self.low_confidence_components_flagged,
            "dedup_merged": self.dedup_merged,
            "mitigations_attached": self.mitigations_attached,
            "severity_recomputed": self.severity_recomputed,
            "strict_mode": self.strict_mode,
            "verifier": self.verifier,
            "prompt_versions": self.prompt_versions,
            "mitigation_catalog_version": self.mitigation_catalog_version,
        }


def _resolve_components_or_quarantine(
    findings: Iterable[Dict[str, Any]],
    components: Sequence[Any],
    *,
    strict: bool,
) -> "tuple[List[Dict[str, Any]], int, int, int]":
    """Validate finding components.

    Non-strict (default): keep every finding. If ``affected_components``
    cannot be resolved, flag ``low_confidence`` and record the original
    names in ``unresolved_affected_components`` so the UI can explain why.

    Strict: drop critical/high findings with no resolvable component,
    flag medium/low. This matches the original implementation and is the
    mode used by the golden eval harness.

    Returns (kept, dropped, quarantined_critical_high, flagged_low_med).
    """
    kept: List[Dict[str, Any]] = []
    dropped = 0
    quarantined_crit_high = 0
    flagged_low_med = 0
    for f in findings or []:
        if not isinstance(f, dict):
            continue
        resolved, unresolved = validate_affected_components(f, components)
        out = dict(f)
        out["affected_components"] = resolved
        if unresolved:
            out["unresolved_affected_components"] = unresolved
        if not resolved:
            sev = str(f.get("severity", "")).lower()
            is_high = sev in ("critical", "high")
            if strict and is_high:
                dropped += 1
                continue
            out["low_confidence"] = True
            _append_low_confidence_reason(
                out, "affected_components did not resolve to any extracted component"
            )
            if is_high:
                quarantined_crit_high += 1
            else:
                flagged_low_med += 1
        kept.append(out)
    return kept, dropped, quarantined_crit_high, flagged_low_med


def _apply_severity(finding: Dict[str, Any]) -> bool:
    """If the finding has ``severity_factors``, recompute severity
    deterministically. Returns True when a recompute happened."""
    factors = finding.get("severity_factors")
    if not isinstance(factors, dict):
        return False
    # Accept partial factor dicts; fill missing keys from 1.
    if not any(k in factors for k in SEVERITY_FACTOR_FIELDS):
        return False
    scored = compute_severity(factors)
    finding["severity_factors"] = scored["factors"]
    finding["severity"] = scored["severity"]
    finding["risk_score"] = scored["score"]
    return True


def _attach_mitigation(finding: Dict[str, Any]) -> bool:
    """Attach a catalog mitigation based on the canonical family."""
    if finding.get("mitigation_id"):
        return False
    _scope, family = canonical_issue_key(finding)
    entry = pick_mitigation_for(family)
    finding["mitigation_id"] = entry["id"]
    finding["mitigation_catalog_version"] = MITIGATION_CATALOG_VERSION
    # Keep the original free-form recommendation as ``recommendation_raw`` and
    # surface the catalog title/body in the primary field so UIs render
    # consistent copy without breaking.
    if finding.get("recommendation"):
        finding.setdefault("recommendation_raw", finding["recommendation"])
    finding["recommendation"] = entry["body"]
    finding["mitigation_title"] = entry["title"]
    finding["mitigation_refs"] = list(entry.get("refs") or [])
    return True


async def run_review_post_processing(
    *,
    findings: Iterable[Dict[str, Any]],
    components: Sequence[Any],
    chunks: Sequence[Chunk],
    llm_service: Any = None,
    verifier_use_llm: Optional[bool] = None,
    verifier_provider: Optional[str] = None,
    prompt_versions_used: Optional[Dict[str, str]] = None,
) -> "tuple[List[Dict[str, Any]], PipelineMetrics]":
    """Run the full deterministic pipeline.

    Args:
        findings: Raw findings from the analyzer.
        components: Components from the extraction stage.
        chunks: Document chunks (for the verifier).
        llm_service: Optional, enables LLM-backed verifier second pass.
        verifier_use_llm: Force enable/disable the LLM verifier.
        verifier_provider: Optional verifier provider override.
        prompt_versions_used: Map of prompt_key → semver for versions used
            by the analyzer. Stored in metrics for reproducibility.

    Returns:
        (processed_findings, metrics)
    """
    findings_list = list(findings or [])
    normalized_findings: List[Dict[str, Any]] = []
    for finding in findings_list:
        fd = _finding_to_dict(finding)
        if isinstance(fd, dict):
            normalized_findings.append(fd)
        else:
            logger.debug("Skipping non-dict finding in review pipeline", {"type": type(finding).__name__})
    strict = _strict_mode_enabled()
    metrics = PipelineMetrics(findings_in=len(findings_list), strict_mode=strict)
    metrics.findings_unparseable_dropped = len(findings_list) - len(normalized_findings)

    # Stage: resolve components.
    stage1, dropped, quarantined_hi, flagged = _resolve_components_or_quarantine(
        normalized_findings, components, strict=strict
    )
    metrics.unresolved_components_dropped = dropped
    metrics.unresolved_components_quarantined = quarantined_hi
    metrics.low_confidence_components_flagged = flagged

    # Stage: attach canonical key and recompute severity where factors present.
    for f in stage1:
        scope, family = canonical_issue_key(f)
        f["canonical_issue_key"] = f"{scope}::{family}"
        f["weakness_family"] = family
        if _apply_severity(f):
            metrics.severity_recomputed += 1

    # Stage: dedup.
    stage2, merged = dedup_findings(stage1)
    metrics.dedup_merged = merged

    # Stage: verifier.
    stage3, vstats = await verify_findings(
        stage2,
        chunks,
        llm_service=llm_service,
        use_llm=verifier_use_llm,
        provider_override=verifier_provider,
        strict=strict,
    )
    metrics.verifier = vstats.as_dict()

    # Stage: mitigation catalog.
    for f in stage3:
        if _attach_mitigation(f):
            metrics.mitigations_attached += 1

    # Stage: record prompt versions.
    versions = {
        "security_analysis": get_prompt_version("security_analysis"),
        "component_extraction": get_prompt_version("component_extraction"),
        "evidence_verifier": get_prompt_version("evidence_verifier"),
    }
    if prompt_versions_used:
        versions.update(prompt_versions_used)
    metrics.prompt_versions = versions
    for f in stage3:
        f.setdefault("prompt_version", versions["security_analysis"])

    metrics.findings_out = len(stage3)

    logger.info("Review pipeline post-processing complete", metrics.as_dict())
    return stage3, metrics
