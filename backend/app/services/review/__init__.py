"""
Security review pipeline package.

Houses the post-LLM, deterministic stages of the review:

- text_chunking: overlap-aware chunker (replaces silent content[:N] truncation)
- prompt_versions: semver registry for prompts (reproducibility)
- severity_scoring: deterministic severity computed from elicited factors
- finding_validation: validate affected_components resolve to real ids
- finding_dedup: cross-framework dedup via canonical issue key
- mitigation_catalog: versioned mitigation library; findings reference by id
- evidence_verifier: verifier pass that drops / flags ungrounded findings
- review_pipeline: orchestrator that runs the above over analyzer output
"""

from app.services.review.text_chunking import Chunk, chunk_document
from app.services.review.prompt_versions import (
    PROMPT_VERSIONS,
    get_prompt_version,
)
from app.services.review.severity_scoring import (
    SEVERITY_FACTOR_FIELDS,
    compute_severity,
    severity_from_score,
)
from app.services.review.finding_validation import (
    validate_affected_components,
)
from app.services.review.finding_dedup import (
    WEAKNESS_FAMILY_MAP,
    canonical_issue_key,
    dedup_findings,
)
from app.services.review.mitigation_catalog import (
    MITIGATION_CATALOG,
    MITIGATION_CATALOG_VERSION,
    get_mitigation,
    pick_mitigation_for,
)
from app.services.review.evidence_verifier import (
    VerifierVerdict,
    verify_findings,
)
from app.services.review.review_pipeline import (
    PipelineMetrics,
    run_review_post_processing,
)

__all__ = [
    "Chunk",
    "chunk_document",
    "PROMPT_VERSIONS",
    "get_prompt_version",
    "SEVERITY_FACTOR_FIELDS",
    "compute_severity",
    "severity_from_score",
    "validate_affected_components",
    "WEAKNESS_FAMILY_MAP",
    "canonical_issue_key",
    "dedup_findings",
    "MITIGATION_CATALOG",
    "MITIGATION_CATALOG_VERSION",
    "get_mitigation",
    "pick_mitigation_for",
    "VerifierVerdict",
    "verify_findings",
    "PipelineMetrics",
    "run_review_post_processing",
]
