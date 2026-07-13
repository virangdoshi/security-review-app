"""
Optimized Security Analysis Service — legacy path.

.. note::

    The canonical analyzer is :class:`HybridSecurityAnalyzer`. This module
    is retained only so ``ANALYSIS_APPROACH=optimized`` keeps working for
    existing deployments. It should not be extended; fix bugs here only
    when necessary and direct new work to the hybrid path.

Earlier revisions of this module advertised coverage of five frameworks
(OWASP / LLM / MITRE / NIST / CIS) via a single prompt, but the
per-framework prompts were built in Python and then discarded: the code
actually called :meth:`LLMService.analyze_security` with the canonical
prompt and synthesized empty lists for the missing frameworks. That
fabrication has been removed. A similar issue existed in
``_synthesize_risks_optimized`` (a detailed synthesis prompt was built
and then never sent). Both dead prompts are gone.

A hardcoded, templated "architecture analysis" stage has also been
removed — it emitted fixed strings per ``component.type`` regardless of
the design and added noise to downstream findings.
"""

from __future__ import annotations

import warnings
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.logging_config import get_logger
from app.models import Component
from app.services.llm_service import LLMService
from app.services.review.prompt_versions import get_prompt_version

logger = get_logger(__name__)


class OptimizedSecurityAnalyzer:
    """Legacy 3-call analyzer. Prefer :class:`HybridSecurityAnalyzer`."""

    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
        warnings.warn(
            "OptimizedSecurityAnalyzer is the legacy path. Use "
            "HybridSecurityAnalyzer (ANALYSIS_APPROACH=hybrid) for new work.",
            DeprecationWarning,
            stacklevel=2,
        )

    async def perform_optimized_analysis(
        self,
        components: List[Component],
        content: str,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run the legacy optimized analysis.

        This now makes **one** LLM call — the single provider-agnostic
        ``analyze_security`` call that the previous "3-call" version
        already relied on for real work. The fabricated MITRE / NIST / CIS
        buckets and the hardcoded architecture templates are gone;
        downstream code should rely on the hybrid analyzer for richer
        coverage.
        """
        start_time = datetime.utcnow()
        logger.info(
            "=== STARTING OPTIMIZED SECURITY ANALYSIS (legacy) ===",
            {
                "component_count": len(components),
                "content_length": len(content or ""),
                "approach": "legacy_single_call",
                "prompt_version": get_prompt_version("security_analysis"),
            },
        )

        analysis_results: Dict[str, Any] = {
            "analysis_timestamp": start_time.isoformat(),
            "stages_completed": [],
            "all_findings": [],
            "all_threats": [],
            "compliance_gaps": [],
            "risk_summary": {},
        }

        try:
            analysis_result = await self.llm_service.analyze_security(
                components=components,
                content=content,
                user_id=user_id or "optimized_analyzer_legacy",
            )
        except Exception as exc:
            logger.error(f"Optimized analysis LLM call failed: {exc}")
            analysis_result = {"findings": [], "threats": []}

        findings = list(analysis_result.get("findings", []) or [])
        threats = list(analysis_result.get("threats", []) or [])

        llm_findings = [
            f for f in findings if isinstance(f, dict) and f.get("ai_related") is True
        ]

        analysis_results["all_findings"] = findings
        analysis_results["all_threats"] = threats
        analysis_results["framework_analysis"] = {
            "owasp_findings": findings,
            "llm_findings": llm_findings,
            "mitre_threats": threats,
            # NIST / CIS were never actually produced by this path despite
            # what the old code advertised; surface honest empties.
            "nist_gaps": [],
            "cis_gaps": [],
            "vulnerabilities": [],
        }
        analysis_results["stages_completed"].append("framework_analysis")

        duration = (datetime.utcnow() - start_time).total_seconds()
        analysis_results["analysis_metrics"] = {
            "total_findings": len(findings),
            "total_threats": len(threats),
            "total_compliance_gaps": 0,
            "critical_findings": sum(
                1
                for f in findings
                if isinstance(f, dict) and str(f.get("severity", "")).lower() == "critical"
            ),
            "high_findings": sum(
                1
                for f in findings
                if isinstance(f, dict) and str(f.get("severity", "")).lower() == "high"
            ),
            "stages_completed": len(analysis_results["stages_completed"]),
            "duration_seconds": duration,
            "llm_calls_used": 1,
            "optimization_level": "legacy_single_call",
            "prompt_version": get_prompt_version("security_analysis"),
            "frameworks_covered": ["OWASP", "LLM Top 10 (when AI components present)"],
            "deprecated": True,
        }

        logger.info(
            "=== OPTIMIZED SECURITY ANALYSIS COMPLETED (legacy) ===",
            analysis_results["analysis_metrics"],
        )
        return analysis_results
