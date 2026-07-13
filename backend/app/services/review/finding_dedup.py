"""
Cross-framework deduplication.

OWASP / MITRE / LLM-Top-10 / NIST / CIS all describe overlapping concerns.
Before this step the same "missing authz on /admin" typically appears 3-4
times. We collapse them via a canonical issue key and merge the framework
references into a single finding.

The canonical key is (component_id or 'global', weakness_family) where
weakness_family is a small shared taxonomy mapped from category strings
on each framework.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

# Ordered small taxonomy; preference is ``re.search`` match against lowercased
# category strings on the finding.
# NOTE: Patterns use a leading word boundary so they only match at token
# starts, but no trailing boundary so stemmed forms match too
# (``misconfig`` → ``misconfiguration``, ``inject`` → ``injection``). The
# first pattern that matches wins; order matters.
WEAKNESS_FAMILY_MAP: Tuple[Tuple[str, str], ...] = (
    (r"\b(a01|bola|idor|access[- ]?control|authori[sz]ation|authori[sz]e|privilege)", "authorization"),
    (r"\b(a07|a02/2021|authn|authenticat|session|mfa|credential)", "authentication"),
    (r"\b(a02|crypto|tls|cipher|hash|kms|encrypt|secret)", "cryptography"),
    (r"\b(a03|inject|sqli|xss|ssti|xxe|command injection|template injection)", "injection"),
    (r"\b(a04|insecure[- ]?design|threat[- ]?model)", "design"),
    (r"\b(a05|misconfig|default[- ]?cred|exposed[- ]?port|wildcard|least[- ]?privilege)", "misconfiguration"),
    (r"\b(a06|supply[- ]?chain|dependenc|outdated|vulnerable component)", "supply_chain"),
    (r"\b(a08|integrity|tamper|ci[- ]?cd)", "integrity"),
    (r"\b(a09|logging|monitoring|audit|siem|alert)", "logging_monitoring"),
    (r"\b(a10|ssrf|server[- ]?side request)", "ssrf"),
    (r"\b(llm0?[12]|prompt injection|insecure output)", "llm_prompt_injection"),
    (r"\b(llm0?3|data poisoning|training data)", "llm_data_poisoning"),
    (r"\b(llm0?[56789]|model (theft|inversion)|excessive agency|adversarial)", "llm_model_abuse"),
    (r"\b(rate[- ]?limit|dos|denial[- ]?of[- ]?service|resource exhaustion)", "availability"),
    (r"\b(privacy|pii|phi|gdpr|ccpa)", "privacy"),
)


_OWASP_TO_FAMILY: Dict[str, str] = {
    "a01": "authorization",
    "a02": "cryptography",
    "a03": "injection",
    "a04": "design",
    "a05": "misconfiguration",
    "a06": "supply_chain",
    "a07": "authentication",
    "a08": "integrity",
    "a09": "logging_monitoring",
    "a10": "ssrf",
}

_LLM_CAT_TO_FAMILY: Dict[str, str] = {
    "llm01": "llm_prompt_injection",
    "llm02": "llm_prompt_injection",
    "llm03": "llm_data_poisoning",
    "llm04": "llm_model_abuse",
    "llm05": "llm_model_abuse",
    "llm06": "llm_model_abuse",
    "llm07": "supply_chain",
    "llm08": "llm_model_abuse",
    "llm09": "privacy",
    "llm10": "availability",
}

_EXPLICIT_CATEGORY_MAP: Dict[str, str] = {
    "authorization": "authorization",
    "authentication": "authentication",
    "cryptography": "cryptography",
    "encryption": "cryptography",
    "injection": "injection",
    "design": "design",
    "misconfiguration": "misconfiguration",
    "supply_chain": "supply_chain",
    "supply chain": "supply_chain",
    "integrity": "integrity",
    "logging": "logging_monitoring",
    "logging_monitoring": "logging_monitoring",
    "monitoring": "logging_monitoring",
    "ssrf": "ssrf",
    "availability": "availability",
    "privacy": "privacy",
}


def _weakness_family(finding: Dict[str, Any]) -> str:
    """Classify a finding into the shared taxonomy.

    Priority:
        1. Explicit ``owasp_category`` (A01-A10) mapping — highest signal.
        2. Explicit ``llm_category`` (LLM01-LLM10) mapping.
        3. ``category`` string matched against the explicit map.
        4. Regex scan over title + description + stride_category for
           free-text classification.
        5. ``"other"`` fallback.
    """
    owasp = str(finding.get("owasp_category", "") or "").strip().lower()
    if owasp:
        key = owasp.split(":", 1)[0].strip()
        if key in _OWASP_TO_FAMILY:
            return _OWASP_TO_FAMILY[key]

    llm_cat = str(finding.get("llm_category", "") or "").strip().lower()
    if llm_cat:
        key = llm_cat.split(":", 1)[0].strip()
        if key in _LLM_CAT_TO_FAMILY:
            return _LLM_CAT_TO_FAMILY[key]

    category = str(finding.get("category", "") or "").strip().lower()
    if category in _EXPLICIT_CATEGORY_MAP:
        return _EXPLICIT_CATEGORY_MAP[category]

    parts: List[str] = [category]
    for key in ("title", "description", "stride_category"):
        v = finding.get(key)
        if isinstance(v, str):
            parts.append(v.lower())
    haystack = " | ".join(p for p in parts if p)
    if not haystack:
        return "other"

    for pattern, family in WEAKNESS_FAMILY_MAP:
        if re.search(pattern, haystack):
            return family
    return "other"


def canonical_issue_key(finding: Dict[str, Any]) -> Tuple[str, str]:
    """Return ``(component_scope, weakness_family)`` key used for dedup.

    ``component_scope`` is the first ``affected_components`` entry (already
    validated to a real id by :func:`validate_affected_components`), or
    ``"global"`` when the finding is system-wide.
    """
    comps = finding.get("affected_components") or []
    if isinstance(comps, str):
        scope = comps.strip().lower() or "global"
    elif comps:
        scope = str(comps[0]).strip().lower()
    else:
        scope = "global"
    return (scope, _weakness_family(finding))


def _merge_list(a: Any, b: Any) -> List[Any]:
    out: List[Any] = []
    for src in (a, b):
        if not src:
            continue
        if isinstance(src, list):
            out.extend(src)
        else:
            out.append(src)
    # Stable dedup
    seen = set()
    dedup: List[Any] = []
    for item in out:
        key = str(item)
        if key not in seen:
            seen.add(key)
            dedup.append(item)
    return dedup


def _merge_findings(primary: Dict[str, Any], other: Dict[str, Any]) -> Dict[str, Any]:
    """Merge ``other`` into ``primary``, preferring the higher-severity view."""
    severity_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1}
    p_rank = severity_rank.get(str(primary.get("severity", "low")).lower(), 0)
    o_rank = severity_rank.get(str(other.get("severity", "low")).lower(), 0)
    winner, loser = (primary, other) if p_rank >= o_rank else (other, primary)

    merged = dict(winner)
    merged["framework_refs"] = _merge_list(
        winner.get("framework_refs"), loser.get("framework_refs")
    )
    merged["source_frameworks"] = _merge_list(
        winner.get("source_frameworks") or [_framework_of(winner)],
        loser.get("source_frameworks") or [_framework_of(loser)],
    )
    merged["merged_finding_ids"] = _merge_list(
        winner.get("merged_finding_ids") or [winner.get("id")],
        loser.get("merged_finding_ids") or [loser.get("id")],
    )
    # Keep recommendations from both, deduped.
    rec_winner = winner.get("recommendation")
    rec_loser = loser.get("recommendation")
    if rec_winner and rec_loser and rec_winner != rec_loser:
        merged["recommendation"] = f"{rec_winner}\n---\n{rec_loser}"
    return merged


def _framework_of(finding: Dict[str, Any]) -> str:
    for key, label in (
        ("owasp_category", "owasp"),
        ("llm_category", "owasp_llm"),
        ("stride_category", "stride"),
        ("mitre_technique", "mitre"),
    ):
        if finding.get(key):
            return label
    return "generic"


def dedup_findings(
    findings: Iterable[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], int]:
    """Dedup findings by canonical issue key.

    Returns:
        (deduped_findings, merged_count)
    """
    groups: Dict[Tuple[str, str], Dict[str, Any]] = {}
    merged_count = 0
    for f in findings or []:
        if not isinstance(f, dict):
            continue
        key = canonical_issue_key(f)
        if key in groups:
            groups[key] = _merge_findings(groups[key], f)
            merged_count += 1
        else:
            # Seed with source framework so downstream code sees at least one ref.
            seeded = dict(f)
            seeded.setdefault("source_frameworks", [_framework_of(f)])
            seeded.setdefault("merged_finding_ids", [f.get("id")])
            groups[key] = seeded
    return list(groups.values()), merged_count
