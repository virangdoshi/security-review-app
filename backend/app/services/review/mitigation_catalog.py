"""
Versioned mitigation catalog.

Replaces free-form ``recommendation`` text with references to a small
curated catalog. Two-layer design:

1. A small in-code catalog keyed by ``mitigation_id`` (str). This gets
   baked into the image and is safe for offline tests / evals.
2. Findings reference ``mitigation_id`` + store the catalog version used
   at analysis time, so a review rendered today is reproducible even if
   the catalog evolves tomorrow.

A DB-backed catalog can layer on later without changing the finding
contract — callers just look up against the same id keys.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

MITIGATION_CATALOG_VERSION = "1.0.0"


MITIGATION_CATALOG: Dict[str, Dict[str, Any]] = {
    "authn.enforce_mfa": {
        "id": "authn.enforce_mfa",
        "title": "Require phishing-resistant MFA for privileged access",
        "body": (
            "Enforce MFA for all administrative and privileged operations, "
            "preferring phishing-resistant factors (WebAuthn / FIDO2). Fall "
            "back to TOTP; disallow SMS for privileged roles."
        ),
        "refs": ["NIST SP 800-63B", "OWASP ASVS 2.8"],
        "applies_to_families": ["authentication"],
    },
    "authz.centralize_policy": {
        "id": "authz.centralize_policy",
        "title": "Centralize authorization policy decisions",
        "body": (
            "Evaluate authorization in a single, audited policy decision point "
            "(PDP) consumed by every service. Remove ad-hoc per-handler checks; "
            "every sensitive operation must pass through the PDP."
        ),
        "refs": ["OWASP Top 10 A01", "NIST SP 800-207 Zero Trust"],
        "applies_to_families": ["authorization"],
    },
    "crypto.tls_and_kms": {
        "id": "crypto.tls_and_kms",
        "title": "TLS 1.2+ in transit; keys in a managed KMS with rotation",
        "body": (
            "Enforce TLS 1.2+ with modern cipher suites on every network hop. "
            "Store keys and secrets in a managed KMS (AWS KMS, GCP KMS, Vault); "
            "enable automatic rotation and revocation; never embed keys in code "
            "or env files."
        ),
        "refs": ["OWASP ASVS 6", "NIST SP 800-57"],
        "applies_to_families": ["cryptography"],
    },
    "injection.parameterized_queries": {
        "id": "injection.parameterized_queries",
        "title": "Parameterize queries and validate inputs at the boundary",
        "body": (
            "Use parameterized queries / prepared statements for all database "
            "access. Validate and normalize inputs at the trust boundary; "
            "reject structurally unexpected payloads rather than sanitizing."
        ),
        "refs": ["OWASP Top 10 A03", "CWE-89"],
        "applies_to_families": ["injection"],
    },
    "design.threat_model_review": {
        "id": "design.threat_model_review",
        "title": "Threat-model the change before implementation",
        "body": (
            "Produce a STRIDE threat model covering data flows, trust "
            "boundaries, and failure modes. Block architectural approval on "
            "a documented mitigation per identified threat."
        ),
        "refs": ["OWASP Top 10 A04", "Microsoft STRIDE"],
        "applies_to_families": ["design"],
    },
    "misconfig.hardening_baseline": {
        "id": "misconfig.hardening_baseline",
        "title": "Apply a reviewed hardening baseline and enforce in CI",
        "body": (
            "Adopt a published baseline (CIS Benchmarks / vendor hardening "
            "guides). Enforce via IaC policy-as-code (OPA, Sentinel) with "
            "build-time failures on drift."
        ),
        "refs": ["CIS Benchmarks", "OWASP Top 10 A05"],
        "applies_to_families": ["misconfiguration"],
    },
    "supply_chain.sbom_and_pin": {
        "id": "supply_chain.sbom_and_pin",
        "title": "Pin dependencies, produce SBOMs, scan before release",
        "body": (
            "Pin all third-party dependencies; generate an SBOM for every "
            "build; block releases on known-critical CVEs via SCA. Verify "
            "artifact signatures where the registry supports them."
        ),
        "refs": ["NIST SSDF", "OWASP Top 10 A06"],
        "applies_to_families": ["supply_chain"],
    },
    "integrity.signed_artifacts": {
        "id": "integrity.signed_artifacts",
        "title": "Sign release artifacts and verify on deploy",
        "body": (
            "Sign build artifacts (container images, binaries) with a "
            "short-lived key from the CI identity; verify signatures in the "
            "deploy pipeline and at the runtime admission controller."
        ),
        "refs": ["SLSA v1.0", "OWASP Top 10 A08"],
        "applies_to_families": ["integrity"],
    },
    "logging.central_audit_trail": {
        "id": "logging.central_audit_trail",
        "title": "Emit tamper-evident, centralized audit logs",
        "body": (
            "Emit structured audit events for every authentication, "
            "authorization, and privileged data operation. Ship to a central "
            "store the application cannot rewrite; alert on gaps."
        ),
        "refs": ["OWASP Top 10 A09", "NIST SP 800-92"],
        "applies_to_families": ["logging_monitoring"],
    },
    "ssrf.egress_allowlist": {
        "id": "ssrf.egress_allowlist",
        "title": "Restrict server-side fetches via egress allowlist",
        "body": (
            "Force outbound HTTP from server components through an egress "
            "proxy that allowlists known hosts. Block RFC1918 and metadata "
            "endpoints by default; reject redirects to disallowed hosts."
        ),
        "refs": ["OWASP Top 10 A10", "CWE-918"],
        "applies_to_families": ["ssrf"],
    },
    "llm.prompt_injection_controls": {
        "id": "llm.prompt_injection_controls",
        "title": "Prompt-injection controls for LLM-integrated flows",
        "body": (
            "Treat all user and tool-sourced strings as untrusted. Separate "
            "system instructions from user content, constrain tool use to "
            "allowlisted functions, and apply output validation before any "
            "downstream action."
        ),
        "refs": ["OWASP LLM Top 10 LLM01", "OWASP LLM Top 10 LLM02"],
        "applies_to_families": ["llm_prompt_injection", "llm_model_abuse"],
    },
    "llm.data_poisoning_controls": {
        "id": "llm.data_poisoning_controls",
        "title": "Provenance and curation for training/RAG data",
        "body": (
            "Track provenance and hashes of every training / RAG corpus "
            "entry. Gate ingest on scanner and human review for untrusted "
            "sources; maintain allowlists for domains that can influence "
            "model output."
        ),
        "refs": ["OWASP LLM Top 10 LLM03"],
        "applies_to_families": ["llm_data_poisoning"],
    },
    "availability.rate_limit_and_quota": {
        "id": "availability.rate_limit_and_quota",
        "title": "Per-principal rate limits and resource quotas",
        "body": (
            "Apply rate limits per authenticated principal and per IP at the "
            "edge; enforce resource quotas on expensive operations (LLM calls, "
            "file conversions). Return 429 with Retry-After."
        ),
        "refs": ["OWASP API Security Top 10 API4"],
        "applies_to_families": ["availability"],
    },
    "privacy.data_minimization": {
        "id": "privacy.data_minimization",
        "title": "Minimize and compartmentalize PII",
        "body": (
            "Classify data flows; remove fields not required for the stated "
            "purpose; restrict PII to dedicated stores with encryption and "
            "access logging. Document retention and deletion obligations."
        ),
        "refs": ["GDPR Art. 5", "NIST Privacy Framework"],
        "applies_to_families": ["privacy"],
    },
    "generic.document_security_decisions": {
        "id": "generic.document_security_decisions",
        "title": "Document the security decision and follow-ups",
        "body": (
            "Capture the chosen mitigation, residual risk, and owner in the "
            "design document; link to the ticket and review at the next "
            "architecture review."
        ),
        "refs": [],
        "applies_to_families": ["other"],
    },
}


def get_mitigation(mitigation_id: str) -> Optional[Dict[str, Any]]:
    """Return the catalog entry for ``mitigation_id`` or ``None``."""
    return MITIGATION_CATALOG.get(mitigation_id)


def pick_mitigation_for(
    weakness_family: str,
    *,
    preferred: Optional[str] = None,
) -> Dict[str, Any]:
    """Return the best catalog entry for a weakness family.

    Honors ``preferred`` when it exists and applies to the family; otherwise
    returns the first catalog entry whose ``applies_to_families`` list
    contains the family; falls back to the generic entry.
    """
    if preferred:
        entry = MITIGATION_CATALOG.get(preferred)
        if entry and weakness_family in (entry.get("applies_to_families") or []):
            return entry
    for entry in MITIGATION_CATALOG.values():
        if weakness_family in (entry.get("applies_to_families") or []):
            return entry
    return MITIGATION_CATALOG["generic.document_security_decisions"]


def all_mitigation_ids() -> Iterable[str]:
    return MITIGATION_CATALOG.keys()


def list_mitigations_for_family(weakness_family: str) -> List[Dict[str, Any]]:
    return [
        entry
        for entry in MITIGATION_CATALOG.values()
        if weakness_family in (entry.get("applies_to_families") or [])
    ]
