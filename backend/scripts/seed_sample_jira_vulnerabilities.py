#!/usr/bin/env python3
"""
Seed Jira with sample vulnerability tickets from SAST, DAST, SCA, bug bounty, and related tools.

Uses the same Jira REST API shape as app/routers/jira.py. Credentials from environment:

  JIRA_URL          e.g. https://your-domain.atlassian.net
  JIRA_USERNAME     email for Cloud, or username for Server/DC
  JIRA_API_TOKEN    API token (Cloud) or personal access token (Server/DC)
  JIRA_PROJECT_KEY  e.g. SEC

Usage:
  cd backend && python scripts/seed_sample_jira_vulnerabilities.py
  python scripts/seed_sample_jira_vulnerabilities.py --dry-run
  python scripts/seed_sample_jira_vulnerabilities.py --limit 10
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

DATA_FILE = Path(__file__).resolve().parent / "data" / "sample_vulnerability_tickets.json"

SEVERITY_PRIORITY = {
    "critical": "Highest",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
}

SCANNER_LABELS = {
    "SAST": "sast",
    "DAST": "dast",
    "SCA": "sca",
    "Bug Bounty": "bug-bounty",
    "IaC Scan": "iac-scan",
    "Secrets Scan": "secrets-scan",
    "Container Scan": "container-scan",
    "API Security": "api-security",
    "Internal Pentest": "internal-pentest",
}


def load_findings(limit: Optional[int] = None) -> List[Dict[str, Any]]:
    with DATA_FILE.open(encoding="utf-8") as f:
        payload = json.load(f)
    findings = payload["findings"]
    if limit is not None:
        findings = findings[:limit]
    return findings


def build_description(finding: Dict[str, Any]) -> str:
    scanner_tool = finding.get("scanner_tool", "Unknown")
    scanner_name = finding.get("scanner_name", "Unknown")
    cwe = ", ".join(finding.get("cwe_ids") or []) or "N/A"
    owasp = ", ".join(finding.get("owasp_2021_categories") or []) or "N/A"
    locations = ", ".join(finding.get("code_locations") or []) or "N/A"

    return f"""h2. Security Finding Details

*Scanner Tool:* {scanner_tool}
*Scanner:* {scanner_name}
*Finding ID:* {finding.get("id", "N/A")}
*Severity:* {finding.get("severity", "unknown").upper()}
*Priority:* {finding.get("priority", "N/A")}
*Component:* {finding.get("component", "N/A")}
*CWE:* {cwe}
*OWASP:* {owasp}
*Location:* {locations}

h3. Description
{finding.get("description", "No description")}

h3. Recommendation
{finding.get("recommendation", "No recommendation")}

---
*Sample ticket generated for Security Review App demo / testing*"""


def build_ticket_payload(
    finding: Dict[str, Any],
    project_key: str,
    extra_labels: List[str],
) -> Dict[str, Any]:
    scanner_tool = finding.get("scanner_tool", "AppSec")
    scanner_label = SCANNER_LABELS.get(scanner_tool, scanner_tool.lower().replace(" ", "-"))
    priority = SEVERITY_PRIORITY.get(finding.get("severity", "low"), "Medium")

    labels = list(extra_labels) + [
        "security",
        "sample-data",
        "appsec",
        scanner_label,
        finding.get("id", "finding"),
    ]

    return {
        "fields": {
            "project": {"key": project_key},
            "summary": f"[{scanner_tool}] {finding.get('title', 'Untitled')}",
            "description": build_description(finding),
            "issuetype": {"name": "Bug"},
            "priority": {"name": priority},
            "labels": labels,
        }
    }


def create_ticket(
    base_url: str,
    username: str,
    api_token: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    url = f"{base_url.rstrip('/')}/rest/api/2/issue"
    response = requests.post(
        url,
        json=payload,
        auth=(username, api_token),
        headers={"Accept": "application/json"},
        timeout=60,
    )
    if response.status_code != 201:
        raise RuntimeError(f"Jira API {response.status_code}: {response.text}")
    data = response.json()
    key = data.get("key")
    return {
        "key": key,
        "id": data.get("id"),
        "url": f"{base_url.rstrip('/')}/browse/{key}",
        "summary": payload["fields"]["summary"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Jira with sample vulnerability tickets")
    parser.add_argument("--dry-run", action="store_true", help="Print payloads without creating tickets")
    parser.add_argument("--limit", type=int, default=None, help="Max tickets to create")
    parser.add_argument("--project-key", default=os.environ.get("JIRA_PROJECT_KEY"))
    parser.add_argument("--labels", nargs="*", default=[], help="Extra Jira labels")
    args = parser.parse_args()

    base_url = os.environ.get("JIRA_URL")
    username = os.environ.get("JIRA_USERNAME")
    api_token = os.environ.get("JIRA_API_TOKEN")
    project_key = args.project_key

    findings = load_findings(args.limit)
    print(f"Loaded {len(findings)} sample findings from {DATA_FILE}")

    if args.dry_run:
        for finding in findings:
            payload = build_ticket_payload(finding, project_key or "DEMO", args.labels)
            print(f"\n--- {finding['id']} ---")
            print(f"Summary: {payload['fields']['summary']}")
            print(f"Priority: {payload['fields']['priority']['name']}")
            print(f"Labels: {', '.join(payload['fields']['labels'])}")
        return 0

    if not all([base_url, username, api_token, project_key]):
        print(
            "Missing credentials. Set JIRA_URL, JIRA_USERNAME, JIRA_API_TOKEN, and JIRA_PROJECT_KEY "
            "(or pass --project-key).",
            file=sys.stderr,
        )
        return 1

    created: List[Dict[str, Any]] = []
    failed: List[Dict[str, Any]] = []

    for finding in findings:
        payload = build_ticket_payload(finding, project_key, args.labels)
        try:
            ticket = create_ticket(base_url, username, api_token, payload)
            created.append({**ticket, "finding_id": finding["id"]})
            print(f"Created {ticket['key']}: {ticket['summary']}")
        except Exception as exc:
            failed.append({"finding_id": finding["id"], "error": str(exc)})
            print(f"FAILED {finding['id']}: {exc}", file=sys.stderr)

    report = {
        "timestamp": datetime.now().isoformat(),
        "created_count": len(created),
        "failed_count": len(failed),
        "created": created,
        "failed": failed,
    }
    report_path = Path(__file__).resolve().parent / "data" / "seed_jira_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nReport written to {report_path}")
    print(f"Created {len(created)} tickets, {len(failed)} failed.")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
