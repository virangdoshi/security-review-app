"""
Prompt version registry.

Every finding records the prompt_version that produced it so we can attribute
regressions to specific prompt changes. Bump the relevant version string when
you meaningfully change the corresponding prompt in
``app/services/prompts/``.
"""

from __future__ import annotations

from typing import Dict

# NOTE: bump these when the underlying prompt changes meaningfully.
# Keep semver. Patch = wording only, Minor = new fields/requirements,
# Major = incompatible output format.
PROMPT_VERSIONS: Dict[str, str] = {
    "security_analysis": "2.0.0",
    "component_extraction": "1.2.0",
    "stride_threats": "1.1.0",
    "gap_analysis": "1.0.0",
    "detailed_risk_analysis": "1.0.0",
    "evidence_verifier": "1.0.0",
}


def get_prompt_version(prompt_key: str) -> str:
    """Return the semver for ``prompt_key`` or ``"0.0.0"`` if unknown."""
    return PROMPT_VERSIONS.get(prompt_key, "0.0.0")
