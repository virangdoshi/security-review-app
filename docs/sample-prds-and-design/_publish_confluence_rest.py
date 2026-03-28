#!/usr/bin/env python3
"""Publish sample PRDs/TDDs to Confluence (REST v2 + STORAGE HTML). Loads backend/.env for auth."""
from __future__ import annotations

import base64
import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
SITE = "https://virangdoshi.atlassian.net"
CREATE_URL = f"{SITE}/wiki/api/v2/pages"
PARENT_ID = "98427"

# Same titles/order as sample markdown files in this folder
PAGES: list[tuple[str, str]] = [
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


def load_env() -> None:
    env_path = Path(__file__).resolve().parents[2] / "backend" / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def md_to_html(md: str) -> str:
    try:
        import markdown

        return markdown.markdown(
            md,
            extensions=["tables", "fenced_code", "nl2br"],
        )
    except ImportError:
        import html

        return "<pre>" + html.escape(md) + "</pre>"


def post_page(title: str, body_md: str, user: str, token: str) -> dict:
    html_body = md_to_html(body_md)
    payload = {
        "spaceId": 98311,
        "status": "current",
        "title": title,
        "parentId": PARENT_ID,
        "body": {"representation": "STORAGE", "value": html_body},
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        CREATE_URL,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    b64 = base64.b64encode(f"{user}:{token}".encode()).decode()
    req.add_header("Authorization", f"Basic {b64}")
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=120, context=ctx) as resp:
        return json.loads(resp.read().decode())


def main() -> int:
    load_env()
    user = os.environ.get("CONFLUENCE_USERNAME") or os.environ.get("CONFLUENCE_USER")
    token = os.environ.get("CONFLUENCE_API_TOKEN")
    if not user or not token:
        print("Missing CONFLUENCE_USERNAME or CONFLUENCE_API_TOKEN", file=sys.stderr)
        return 1

    ok = []
    for title, filename in PAGES:
        path = BASE / filename
        if not path.is_file():
            print("Missing", path, file=sys.stderr)
            return 1
        body = path.read_text(encoding="utf-8")
        try:
            out = post_page(title, body, user, token)
            pid = out.get("id", "?")
            web = (out.get("_links") or {}).get("webui", "")
            ok.append((title, pid, web))
            print("OK", title, pid)
        except urllib.error.HTTPError as e:
            err = e.read().decode()[:2000]
            print("FAIL", title, e.code, err, file=sys.stderr)
            return 1

    print("\nCreated:")
    for title, pid, web in ok:
        print(f"  - {title}")
        print(f"    {SITE}/wiki{web}" if web else f"    id={pid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
