"""
Evidence verifier pass.

For every analyzer-produced finding, confirm that the claim is supported by
text actually present in the design document. Two-layer verification:

1. **Fast local check (no LLM cost):** if the finding carries a
   ``evidence_citations[*].quote`` that appears verbatim (case-insensitive)
   in any chunk's text, the verdict is ``supports`` immediately. This
   handles the common case where the LLM already quoted correctly.

2. **LLM check (optional):** for findings that fail the fast check, ask a
   second LLM call to adjudicate. Temperature 0, strict JSON. The
   verifier provider defaults to the same provider as the main analysis
   but can be overridden via ``SECURITY_VERIFIER_PROVIDER`` env.

The caller gets back the same findings with ``verifier_verdict``,
``verifier_reason``, and (for ``insufficient`` / ``contradicts`` at
medium/low severity) ``low_confidence=True`` set. Critical/high findings
without a ``supports`` verdict are dropped from the returned list and
reported in :class:`VerifierStats`.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from app.logging_config import get_logger
from app.services.review.prompt_versions import get_prompt_version
from app.services.review.text_chunking import Chunk

logger = get_logger(__name__)


VerifierVerdict = str  # "supports" | "contradicts" | "insufficient" | "skipped"


@dataclass
class VerifierStats:
    checked: int = 0
    supports: int = 0
    contradicts: int = 0
    insufficient: int = 0
    skipped: int = 0
    backend_unavailable: int = 0
    dropped_critical_high: int = 0
    quarantined_critical_high: int = 0
    low_confidence_flagged: int = 0
    strict_mode: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {
            "checked": self.checked,
            "supports": self.supports,
            "contradicts": self.contradicts,
            "insufficient": self.insufficient,
            "skipped": self.skipped,
            "backend_unavailable": self.backend_unavailable,
            "dropped_critical_high": self.dropped_critical_high,
            "quarantined_critical_high": self.quarantined_critical_high,
            "low_confidence_flagged": self.low_confidence_flagged,
            "strict_mode": self.strict_mode,
        }


_VERIFIER_SYSTEM_PROMPT = (
    "You are a meticulous security reviewer verifying whether a claim is "
    "supported by the supplied design-document excerpts. Answer with strict "
    "JSON matching the schema. Do NOT invent evidence. A claim is only "
    "'supports' if at least one excerpt substantively justifies the "
    "specific issue described; 'contradicts' if an excerpt clearly refutes "
    "it; otherwise 'insufficient'."
)


_VERIFIER_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {
            "type": "string",
            "enum": ["supports", "contradicts", "insufficient"],
        },
        "reason": {"type": "string"},
        "supporting_quote": {"type": "string"},
    },
    "required": ["verdict", "reason"],
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _fast_check(finding: Dict[str, Any], chunks: Sequence[Chunk]) -> Optional[Tuple[str, str]]:
    """Return (verdict, supporting_quote) if the fast path is decisive."""
    quotes: List[str] = []
    for cite in finding.get("evidence_citations") or []:
        q = (cite or {}).get("quote")
        if q:
            quotes.append(q)
    # Back-compat: old schema used `evidence` as free text; if it happens to
    # appear verbatim in the doc, accept it.
    legacy = finding.get("evidence")
    if isinstance(legacy, str) and len(legacy.strip()) > 20:
        quotes.append(legacy)

    if not quotes:
        return None

    doc_concat_norm = _normalize(" ".join(c.text for c in chunks))
    for quote in quotes:
        q_norm = _normalize(quote)
        # Reject trivially-short quotes so we don't greenlight generic words.
        if len(q_norm) >= 25 and q_norm in doc_concat_norm:
            return ("supports", quote)
    return None


_BACKEND_UNAVAILABLE_REASON = "verifier backend unavailable"


async def _llm_check(
    llm_service: Any,
    finding: Dict[str, Any],
    chunks: Sequence[Chunk],
    provider: Optional[str],
) -> Tuple[str, str]:
    """Ask the LLM to adjudicate. Returns (verdict, reason)."""
    # Select top-3 chunks by crude lexical overlap with the finding text.
    haystack = " ".join(
        str(finding.get(k, "") or "")
        for k in ("title", "description", "category", "owasp_category", "llm_category")
    ).lower()
    tokens = {t for t in re.findall(r"[a-z0-9]{4,}", haystack)}

    def overlap(c: Chunk) -> int:
        text_l = c.text.lower()
        return sum(1 for t in tokens if t in text_l)

    ranked = sorted(chunks, key=overlap, reverse=True)[:3]
    excerpts = "\n\n---\n\n".join(f"[chunk {c.id}] {c.text[:2000]}" for c in ranked)

    user_prompt = (
        f"FINDING TITLE: {finding.get('title', '')}\n"
        f"FINDING DESCRIPTION: {finding.get('description', '')}\n"
        f"FINDING CATEGORY: {finding.get('category') or finding.get('owasp_category') or finding.get('llm_category') or 'n/a'}\n\n"
        f"DESIGN DOCUMENT EXCERPTS:\n{excerpts}\n\n"
        "Decide: does the design document substantively support the finding? "
        "Respond as JSON: {\"verdict\": \"supports|contradicts|insufficient\", "
        "\"reason\": \"...\", \"supporting_quote\": \"verbatim span if verdict=supports\"}"
    )

    try:
        # Try structured_completion if available; fall back to a plain
        # chat-style call surfaced through analyze_security hooks.
        if hasattr(llm_service, "structured_completion"):
            result = await llm_service.structured_completion(
                system=_VERIFIER_SYSTEM_PROMPT,
                user=user_prompt,
                schema=_VERIFIER_SCHEMA,
                provider=provider,
                temperature=0.0,
                operation="evidence_verifier",
            )
            if isinstance(result, dict):
                verdict = str(result.get("verdict", "insufficient")).lower()
                if verdict not in ("supports", "contradicts", "insufficient"):
                    verdict = "insufficient"
                return (verdict, str(result.get("reason", "")))
        # Fallback: no structured_completion available. Treat as
        # "backend unavailable" so the caller can decide to skip rather
        # than silently drop every finding.
        logger.warning(
            "Verifier: structured_completion not available on llm_service, "
            "skipping verification"
        )
        return ("insufficient", _BACKEND_UNAVAILABLE_REASON)
    except Exception as exc:
        logger.warning("Verifier call failed: %s", exc)
        return ("insufficient", f"verifier error: {exc}")


def _severity_is_high_tier(severity: Any) -> bool:
    return str(severity or "").lower() in ("critical", "high")


def _add_reason(finding: Dict[str, Any], reason: str) -> None:
    reasons = finding.get("low_confidence_reasons")
    if not isinstance(reasons, list):
        reasons = []
        finding["low_confidence_reasons"] = reasons
    if reason not in reasons:
        reasons.append(reason)


async def verify_findings(
    findings: Iterable[Dict[str, Any]],
    chunks: Sequence[Chunk],
    *,
    llm_service: Any = None,
    use_llm: Optional[bool] = None,
    provider_override: Optional[str] = None,
    strict: Optional[bool] = None,
) -> Tuple[List[Dict[str, Any]], VerifierStats]:
    """Run the verifier over ``findings``.

    Args:
        findings: Iterable of finding dicts.
        chunks: Document chunks the findings should be grounded in.
        llm_service: Optional LLM service for the LLM-backed second pass.
        use_llm: Force-enable / disable LLM verification. Defaults to the
            ``SECURITY_VERIFIER_LLM`` env (default: ``true`` when
            ``llm_service`` is provided).
        provider_override: Optional verifier provider (else reads
            ``SECURITY_VERIFIER_PROVIDER`` or uses the main provider).
        strict: When ``True``, drop critical/high findings whose evidence
            can't be substantiated. When ``False`` (default), keep them
            but flag ``low_confidence=True`` with a reason. When ``None``,
            reads ``SECURITY_REVIEW_STRICT`` env (default ``false``).

    Returns:
        (kept_findings, stats). In strict mode, dropped critical/high
        findings are omitted from ``kept_findings`` but their count is
        recorded in stats.
    """
    stats = VerifierStats()
    if not findings:
        return [], stats

    if strict is None:
        strict = os.getenv("SECURITY_REVIEW_STRICT", "false").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
    stats.strict_mode = bool(strict)

    if use_llm is None:
        env_flag = os.getenv("SECURITY_VERIFIER_LLM", "true" if llm_service else "false")
        use_llm = env_flag.strip().lower() in ("1", "true", "yes", "on")
    provider = provider_override or os.getenv("SECURITY_VERIFIER_PROVIDER") or None

    kept: List[Dict[str, Any]] = []
    verifier_version = get_prompt_version("evidence_verifier")

    def _handle_non_support(
        finding: Dict[str, Any],
        *,
        reason: str,
        backend_unavailable: bool = False,
    ) -> None:
        """Apply severity policy for non-supporting verdicts."""
        if backend_unavailable:
            stats.backend_unavailable += 1
        if _severity_is_high_tier(finding.get("severity")):
            if strict and not backend_unavailable:
                stats.dropped_critical_high += 1
                return
            finding["low_confidence"] = True
            _add_reason(finding, reason)
            stats.quarantined_critical_high += 1
            kept.append(finding)
            return
        finding["low_confidence"] = True
        _add_reason(finding, reason)
        stats.low_confidence_flagged += 1
        kept.append(finding)

    for finding in findings:
        if not isinstance(finding, dict):
            continue
        stats.checked += 1

        # Attach fields unconditionally so downstream UI always sees them.
        finding = dict(finding)
        finding.setdefault("verifier_version", verifier_version)

        fast = _fast_check(finding, chunks)
        if fast is not None:
            verdict, quote = fast
            finding["verifier_verdict"] = verdict
            finding["verifier_reason"] = "verbatim quote matched document"
            finding.setdefault("evidence_citations", [])
            if quote and not any(
                (c or {}).get("quote") == quote for c in finding["evidence_citations"]
            ):
                finding["evidence_citations"].append({"quote": quote, "source": "fast_check"})
            stats.supports += 1
            kept.append(finding)
            continue

        if not use_llm or llm_service is None:
            finding["verifier_verdict"] = "skipped"
            finding["verifier_reason"] = "llm verifier disabled or unavailable"
            stats.skipped += 1
            _handle_non_support(
                finding,
                reason="evidence verifier disabled",
                backend_unavailable=(llm_service is None),
            )
            continue

        verdict, reason = await _llm_check(llm_service, finding, chunks, provider)
        finding["verifier_verdict"] = verdict
        finding["verifier_reason"] = reason
        if verdict == "supports":
            stats.supports += 1
            kept.append(finding)
            continue
        if verdict == "contradicts":
            stats.contradicts += 1
        else:
            stats.insufficient += 1

        backend_unavailable = reason == _BACKEND_UNAVAILABLE_REASON
        _handle_non_support(
            finding,
            reason=(
                "verifier backend unavailable; finding kept unverified"
                if backend_unavailable
                else f"verifier {verdict}: {reason}"
            ),
            backend_unavailable=backend_unavailable,
        )

    return kept, stats
