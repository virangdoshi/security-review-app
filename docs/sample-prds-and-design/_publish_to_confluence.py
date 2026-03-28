#!/usr/bin/env python3
"""Emit JSON payloads for Confluence page creation (for MCP). Not executed against API."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
CLOUD_ID = "e1d95148-7f53-4be9-b3ae-1a68a3a0e01a"
SPACE_ID = "98311"

PAGES = [
    ("PRD: Identity Verification & KYC Refresh", "PRD-identity-verification-kyc-refresh.md"),
    ("PRD: Patient Consent & Revocation Platform", "PRD-patient-consent-revocation-platform.md"),
    ("PRD: Real-Time Fraud Alerts & Case Management", "PRD-fraud-alerts-case-management.md"),
    ("PRD: Subscription Billing & Proration Engine", "PRD-subscription-billing-proration.md"),
    ("PRD: In-App Messaging & PHI-Safe Notifications", "PRD-phi-safe-in-app-messaging.md"),
    ("TDD: Event Sourcing for Ledger & Audit Trail", "TDD-event-sourcing-ledger-audit.md"),
    ("TDD: Multi-Region Active-Active API Gateway", "TDD-multi-region-api-gateway.md"),
    ("TDD: Secrets Rotation & Vault Integration", "TDD-secrets-rotation-vault.md"),
    ("TDD: Rate Limiting & Abuse Detection Service", "TDD-rate-limiting-abuse-detection.md"),
    ("TDD: Analytics & ML Feature Pipeline", "TDD-analytics-ml-feature-pipeline.md"),
]


def main() -> None:
    out_dir = BASE / "_mcp_payloads"
    out_dir.mkdir(exist_ok=True)
    for i, (title, filename) in enumerate(PAGES, start=1):
        body = (BASE / filename).read_text(encoding="utf-8")
        payload = {
            "cloudId": CLOUD_ID,
            "spaceId": SPACE_ID,
            "title": title,
            "body": body,
            "contentFormat": "markdown",
            "status": "current",
        }
        path = out_dir / f"page_{i:02d}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        print(path, len(path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
