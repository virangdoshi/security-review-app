"""
Hybrid Security Analysis Service — canonical pipeline.

This is the default analyzer path (``ANALYSIS_APPROACH=hybrid``). It deliberately
keeps the LLM surface small and pushes determinism into
:mod:`app.services.review`:

    1. Chunk the document (no silent truncation).
    2. Call :meth:`LLMService.analyze_security` once per chunk, passing any
       retrieved context (design-doc chunks, Confluence / Pinecone hits).
    3. Merge chunk-level findings, deduping later via the review pipeline.
    4. Return a structure compatible with what ``analysis_service`` expects.

Historical note: earlier revisions of this file built a 180-line inline
prompt and a separate "risk synthesis" prompt, neither of which was ever
sent to the model — both code paths invoked
:meth:`LLMService.analyze_security` and ignored the locally-constructed
prompts. Those dead prompts have been removed. The canonical analysis
prompt lives in :mod:`app.services.prompts.llm_unified_prompts`.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence

from app.logging_config import get_logger
from app.models import Component
from app.services.llm_service import LLMService
from app.services.review.prompt_versions import get_prompt_version
from app.services.review.text_chunking import Chunk, chunk_document

logger = get_logger(__name__)

def _as_dict(obj: Any) -> Optional[Dict[str, Any]]:
    """Normalize Pydantic models / mapping-like objects to plain dicts."""
    if isinstance(obj, dict):
        return obj
    if hasattr(obj, "model_dump"):
        try:
            return obj.model_dump()
        except Exception:
            return None
    if hasattr(obj, "dict"):
        try:
            return obj.dict()
        except Exception:
            return None
    return None


class HybridSecurityAnalyzer:
    """Hybrid (canonical) security analyzer.

    Runs a single logical pass over the document — per-chunk when the
    document is large — and returns merged results. Risk synthesis is
    intentionally left to a downstream stage if the product wants it; the
    previous "stage 2" synthesis just re-called ``analyze_security`` with
    no useful additional signal, so it was removed to keep cost and
    complexity down.
    """

    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service

    async def perform_hybrid_analysis(
        self,
        content: str,
        user_id: Optional[str] = None,
        *,
        doc_id: Optional[str] = None,
        components: Optional[Sequence[Component]] = None,
        context_chunks: Optional[List[Dict[str, Any]]] = None,
        provider: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run the hybrid security analysis.

        Args:
            content: Full design document text. Never truncated silently.
            user_id: Passed through for moderation / tracing.
            doc_id: Optional document id for stable chunk ids.
            components: Optional pre-extracted components; passed into the
                analysis prompt so findings can cite them by name.
            context_chunks: Optional retrieved context (org KB, past
                reviews) injected into the LLM prompt.
            provider: Optional provider override.

        Returns:
            Dict with: ``comprehensive_analysis`` (per-framework bucketed
            findings, kept for back-compat), ``all_findings``,
            ``all_threats``, ``compliance_gaps``, ``risk_summary`` (empty
            placeholder; synthesis is now the caller's job), ``chunks``
            (list of :class:`Chunk` used), and ``analysis_metrics``.
        """
        start_time = datetime.utcnow()
        logger.info(
            "=== STARTING HYBRID SECURITY ANALYSIS ===",
            {
                "content_length": len(content or ""),
                "user_id": user_id,
                "doc_id": doc_id,
                "component_count": len(components or []),
                "context_chunk_count": len(context_chunks or []),
                "provider": provider or getattr(self.llm_service, "default_provider", None),
                "prompt_version": get_prompt_version("security_analysis"),
            },
        )

        if not content:
            raise ValueError("Hybrid analysis requires non-empty content")

        chunks: List[Chunk] = chunk_document(content, doc_id=doc_id)

        all_findings: List[Dict[str, Any]] = []
        all_threats: List[Dict[str, Any]] = []
        extracted_components: List[Dict[str, Any]] = []

        # Run one LLM call per chunk. For single-chunk documents this is
        # equivalent to the previous behaviour; for larger docs we now
        # actually analyze the whole text.
        for chunk in chunks:
            try:
                result = await self.llm_service.analyze_security(
                    components=list(components or []),
                    content=chunk.text,
                    user_id=user_id,
                    context_chunks=context_chunks,
                    provider=provider,
                )
            except Exception as exc:
                logger.error(
                    "Chunk analysis failed",
                    {"chunk_id": chunk.id, "error": str(exc)},
                )
                # Fail fast — do not continue and return an empty "successful" review.
                raise RuntimeError(
                    f"Security analysis failed: {exc}"
                ) from exc

            # Stamp chunk + prompt metadata on every finding so the verifier
            # and the UI can trace back.
            raw_chunk_findings = list(result.get("findings", []) or [])
            chunk_findings: List[Dict[str, Any]] = []
            for raw_f in raw_chunk_findings:
                f = _as_dict(raw_f)
                if not isinstance(f, dict):
                    continue
                f.setdefault("id", str(uuid.uuid4()))
                f.setdefault("prompt_version", get_prompt_version("security_analysis"))
                # Seed an evidence_citations entry from chunk context if the
                # model only produced a legacy ``evidence`` string.
                if not f.get("evidence_citations") and isinstance(f.get("evidence"), str):
                    f["evidence_citations"] = [
                        {
                            "quote": f["evidence"],
                            "chunk_id": chunk.id,
                            "doc_id": chunk.doc_id,
                        }
                    ]
                else:
                    for cite in f.get("evidence_citations") or []:
                        if isinstance(cite, dict):
                            cite.setdefault("chunk_id", chunk.id)
                            cite.setdefault("doc_id", chunk.doc_id)
                chunk_findings.append(f)
            all_findings.extend(chunk_findings)

            for t in result.get("threats", []) or []:
                if isinstance(t, dict):
                    t.setdefault("id", str(uuid.uuid4()))
                    t.setdefault("prompt_version", get_prompt_version("security_analysis"))
                    all_threats.append(t)

            # analyze_security does not always return components; the first
            # chunk usually has the highest signal for extraction.
            for c in result.get("components", []) or []:
                if isinstance(c, dict) and c.get("name"):
                    extracted_components.append(c)

        # Normalize threats to the shape the rest of the pipeline expects.
        normalized_threats: List[Dict[str, Any]] = []
        for t in all_threats:
            comp = t.get("component") or t.get("affected_component")
            affected = t.get("affected_assets", t.get("affected_components", [comp] if comp else []))
            if not isinstance(affected, list):
                affected = [affected] if affected else []
            normalized_threats.append(
                {
                    "id": t.get("id"),
                    "tactic": t.get("stride_category", t.get("category", "Unknown")),
                    "category": t.get("category", t.get("stride_category", "Unknown")),
                    "technique": t.get("title", t.get("attack_vector", "Security Threat")),
                    "title": t.get("title", "Security Threat"),
                    "description": t.get("description", ""),
                    "affected_components": affected,
                    "likelihood": t.get("likelihood", "medium"),
                    "impact": t.get("impact", "medium"),
                    "mitigation": t.get("mitigation", ""),
                    "framework": t.get("framework", "comprehensive"),
                    "prompt_version": t.get("prompt_version"),
                }
            )

        # Dedup components by (name, type) so multi-chunk runs don't
        # double-count.
        component_dedup: Dict[str, Dict[str, Any]] = {}
        for c in extracted_components:
            key = f"{(c.get('name') or '').strip().lower()}::{(c.get('type') or '').strip().lower()}"
            if key not in component_dedup:
                component_dedup[key] = c

        ai_findings = [
            f for f in all_findings
            if isinstance(f, dict) and f.get("ai_related") is True
        ]

        comprehensive_analysis: Dict[str, Any] = {
            "components": list(component_dedup.values()),
            "owasp_findings": all_findings,  # single canonical list
            "llm_findings": ai_findings,
            "mitre_threats": normalized_threats,
            "nist_gaps": [],
            "cis_gaps": [],
            "vulnerabilities": [],
            "samm_maturity_gaps": [],
            "analysis_summary": {
                "total_components": len(component_dedup),
                "ai_components_detected": sum(
                    1
                    for c in component_dedup.values()
                    if any("ai" in str(v).lower() or "llm" in str(v).lower() for v in c.values())
                ),
                "chunks_processed": len(chunks),
            },
        }

        duration = (datetime.utcnow() - start_time).total_seconds()
        analysis_results: Dict[str, Any] = {
            "analysis_timestamp": start_time.isoformat(),
            "stages_completed": ["comprehensive_analysis"],
            "all_findings": all_findings,
            "all_threats": normalized_threats,
            "compliance_gaps": [],
            "comprehensive_analysis": comprehensive_analysis,
            "risk_summary": {
                "top_risks": [],
                "remediation_roadmap": {"immediate": [], "short_term": [], "long_term": []},
                "overall_risk_level": "medium",
                "risk_metrics": {
                    "critical_count": sum(1 for f in all_findings if _severity_of(f) == "critical"),
                    "high_count": sum(1 for f in all_findings if _severity_of(f) == "high"),
                    "medium_count": sum(1 for f in all_findings if _severity_of(f) == "medium"),
                    "low_count": sum(1 for f in all_findings if _severity_of(f) == "low"),
                    "total_risks": len(all_findings),
                    "cross_framework_correlations": 0,
                    "average_risk_score": 0.0,
                },
                "business_impact_summary": "",
                "executive_summary": "",
                "compliance_status": {
                    "owasp_compliance": "partial",
                    "nist_compliance": "unknown",
                    "cis_compliance": "unknown",
                    "llm_security": "partial" if ai_findings else "not_applicable",
                },
                "recommendations": {"strategic": [], "tactical": [], "operational": []},
            },
            "chunks": [
                {
                    "id": c.id,
                    "index": c.index,
                    "char_start": c.char_start,
                    "char_end": c.char_end,
                    "doc_id": c.doc_id,
                }
                for c in chunks
            ],
            "analysis_metrics": {
                "analysis_type": "hybrid_security_review",
                "total_findings": len(all_findings),
                "total_threats": len(normalized_threats),
                "total_compliance_gaps": 0,
                "critical_findings": sum(1 for f in all_findings if _severity_of(f) == "critical"),
                "high_findings": sum(1 for f in all_findings if _severity_of(f) == "high"),
                "stages_completed": 1,
                "duration_seconds": duration,
                "llm_calls_used": len(chunks),
                "chunks_processed": len(chunks),
                "prompt_version": get_prompt_version("security_analysis"),
                "provider": provider or getattr(self.llm_service, "default_provider", None),
                "frameworks_covered": ["OWASP", "MITRE", "LLM Top 10 (when AI components present)"],
            },
        }

        logger.info(
            "=== HYBRID SECURITY ANALYSIS COMPLETED ===",
            {
                "total_findings": len(all_findings),
                "total_threats": len(normalized_threats),
                "chunks_processed": len(chunks),
                "duration_seconds": duration,
                "llm_calls_used": len(chunks),
            },
        )
        return analysis_results


def _severity_of(finding: Any) -> str:
    if isinstance(finding, dict):
        return str(finding.get("severity", "") or "").lower()
    return str(getattr(finding, "severity", "") or "").lower()
