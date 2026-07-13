"""
Deterministic severity scoring.

Replaces the free-form ``risk_score: 8.5`` hallucination with a score computed
from four LLM-elicited factors. The factors themselves are still reasoned by
the model, but the arithmetic is in Python and auditable — two reviewers with
the same factors will always get the same score.

Factor semantics (each 1-5):
    likelihood        — how probable is successful exploitation given the
                        design as described.
    impact            — blast radius if exploited (confidentiality / integrity
                        / availability).
    exposure          — attack-surface reachability (internet > intranet >
                        trusted-zone).
    data_sensitivity  — sensitivity of data at risk (public < internal <
                        confidential < PII/PHI/PCI).

score = likelihood * impact * (0.6 + 0.1*exposure + 0.1*data_sensitivity) / 2.5
    → bounded to [0.0, 10.0], monotonic in every factor.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

SEVERITY_FACTOR_FIELDS: Tuple[str, ...] = (
    "likelihood",
    "impact",
    "exposure",
    "data_sensitivity",
)

_FACTOR_MIN = 1
_FACTOR_MAX = 5

# Thresholds for mapping a numeric score to a severity label. Kept explicit
# instead of quartiles so product can tune without touching the formula.
_SEVERITY_BANDS = (
    (8.0, "critical"),
    (6.0, "high"),
    (3.5, "medium"),
    (0.0, "low"),
)


def _clamp(value: int) -> int:
    if not isinstance(value, (int, float)):
        return _FACTOR_MIN
    return max(_FACTOR_MIN, min(_FACTOR_MAX, int(value)))


def compute_severity(factors: Dict[str, Any]) -> Dict[str, Any]:
    """Compute score + severity label from the four factors.

    Args:
        factors: Mapping that should contain the four keys in
            :data:`SEVERITY_FACTOR_FIELDS`. Missing or malformed values are
            clamped to the minimum (1) so the result is always defined.

    Returns:
        Dict with keys ``score`` (float, 0-10), ``severity`` (str), and
        ``factors`` (the clamped integer factors actually used).
    """
    clamped = {k: _clamp(factors.get(k, _FACTOR_MIN)) for k in SEVERITY_FACTOR_FIELDS}

    likelihood = clamped["likelihood"]
    impact = clamped["impact"]
    exposure = clamped["exposure"]
    data_sensitivity = clamped["data_sensitivity"]

    # Base ranges from (1*1)=1 to (5*5)=25.
    base = likelihood * impact
    modifier = 0.6 + 0.1 * exposure + 0.1 * data_sensitivity
    # base*modifier max = 25 * (0.6 + 0.5 + 0.5) = 25 * 1.6 = 40; /4 → 10.
    raw = (base * modifier) / 4.0
    score = round(max(0.0, min(10.0, raw)), 2)

    return {"score": score, "severity": severity_from_score(score), "factors": clamped}


def severity_from_score(score: float) -> str:
    for threshold, label in _SEVERITY_BANDS:
        if score >= threshold:
            return label
    return "low"
