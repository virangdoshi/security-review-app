#!/usr/bin/env python3
"""
OpenAI vs Gemini security analysis parity check.

Runs the same document through both providers and compares:
- Finding count
- Presence of citation_url, full recommendation, metadata.recommendation_details
- Priority distribution

Usage (from repo root):
  cd backend && python -m scripts.security_parity_check

Requires OPENAI_API_KEY and GEMINI_API_KEY in env (or .env).
"""

import asyncio
import os
import sys
from pathlib import Path

# Add backend to path so app is importable
backend = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend))
os.chdir(backend)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from app.models import Component
from app.services.llm_service import LLMService


SAMPLE_DOC = """
# Sample API Design

## Overview
User-facing REST API for a tenant-aware SaaS. Users belong to tenants; resources are scoped by tenant_id.

## Components
- **API Gateway**: REST API, validates JWT and forwards to backend.
- **Backend Service**: Python/FastAPI, implements /users/{id}, /orders, /admin/users.
- **PostgreSQL**: Stores users, orders; tenant_id on all tables.

## Endpoints
- GET /users/{id} — returns user profile (no tenant check in doc).
- GET /orders — list orders for current user.
- GET /admin/users — listed as "admin only" but no auth detail.
"""


def summarize_findings(provider: str, findings: list) -> dict:
    out = {
        "provider": provider,
        "count": len(findings),
        "with_citation_url": 0,
        "with_recommendation_detail": 0,
        "with_metadata_recommendation_details": 0,
        "priority_dist": {},
    }
    for f in findings:
        if getattr(f, "citation_url", None):
            out["with_citation_url"] += 1
        rec = getattr(f, "recommendation", "") or ""
        if "Detailed Steps" in rec or "Fix Code" in rec:
            out["with_recommendation_detail"] += 1
        meta = getattr(f, "metadata", {}) or {}
        if meta.get("recommendation_details"):
            out["with_metadata_recommendation_details"] += 1
        p = getattr(f, "priority", None)
        if p is not None:
            pstr = p.value if hasattr(p, "value") else str(p)
            out["priority_dist"][pstr] = out["priority_dist"].get(pstr, 0) + 1
    return out


async def main():
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    if not openai_key:
        print("OPENAI_API_KEY not set; skipping OpenAI.")
    if not gemini_key:
        print("GEMINI_API_KEY not set; skipping Gemini.")

    components = [
        Component(name="API Gateway", type="api", description="REST API, JWT validation"),
        Component(name="Backend Service", type="backend", description="FastAPI, /users, /orders, /admin"),
        Component(name="PostgreSQL", type="database", description="Users, orders, tenant_id"),
    ]
    content = SAMPLE_DOC.strip()

    service = LLMService()
    results = {}

    if service.openai_client:
        print("Running OpenAI security analysis...")
        try:
            out = await service.analyze_security(components, content, provider="openai")
            findings = out.get("findings", [])
            results["openai"] = summarize_findings("openai", findings)
            results["openai"]["findings"] = findings
            print(f"  OpenAI: {len(findings)} findings")
        except Exception as e:
            print(f"  OpenAI failed: {e}")
            results["openai"] = {"provider": "openai", "error": str(e)}

    if service.gemini_client:
        print("Running Gemini security analysis...")
        try:
            out = await service.analyze_security(components, content, provider="gemini")
            findings = out.get("findings", [])
            results["gemini"] = summarize_findings("gemini", findings)
            results["gemini"]["findings"] = findings
            print(f"  Gemini: {len(findings)} findings")
        except Exception as e:
            print(f"  Gemini failed: {e}")
            results["gemini"] = {"provider": "gemini", "error": str(e)}

    # Parity comparison
    print("\n--- Parity summary ---")
    if "openai" in results and "error" not in results["openai"]:
        o = results["openai"]
        print(f"OpenAI: count={o['count']}, citation_url={o['with_citation_url']}, rec_detail={o['with_recommendation_detail']}, meta_rec_details={o['with_metadata_recommendation_details']}, priorities={o['priority_dist']}")
    if "gemini" in results and "error" not in results["gemini"]:
        g = results["gemini"]
        print(f"Gemini: count={g['count']}, citation_url={g['with_citation_url']}, rec_detail={g['with_recommendation_detail']}, meta_rec_details={g['with_metadata_recommendation_details']}, priorities={g['priority_dist']}")

    if "openai" in results and "gemini" in results and "error" not in results["openai"] and "error" not in results["gemini"]:
        o, g = results["openai"], results["gemini"]
        if g["with_citation_url"] < o["with_citation_url"] or g["with_recommendation_detail"] < o["with_recommendation_detail"] or g["with_metadata_recommendation_details"] < o["with_metadata_recommendation_details"]:
            print("\nNote: Gemini has fewer enriched fields than OpenAI; see docs/GEMINI_OPENAI_SECURITY_PARITY_REVIEW.md and ensure Gemini path uses full Finding mapping.")
        else:
            print("\nParity: Gemini findings have comparable enrichment to OpenAI.")


if __name__ == "__main__":
    asyncio.run(main())
