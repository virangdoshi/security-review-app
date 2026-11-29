"""Gemini-specific analysis operations used by :class:`LLMService`."""

import json
import re
import uuid
from typing import Any, Dict, List, Optional

from app.logging_config import get_logger
from app.models import Component, Threat
from app.services.prompts.llm_unified_prompts import (
    get_component_extraction_system_prompt,
    get_detailed_risk_analysis_system_prompt,
    get_gap_analysis_system_prompt,
    get_stride_threat_system_prompt,
    prepare_detailed_risk_analysis_user_prompt,
    prepare_gap_analysis_user_prompt,
    prepare_stride_threat_user_prompt,
)

try:
    from google.genai import types as genai_types
except Exception:
    genai_types = None

logger = get_logger("app.services.llm_service")


class GeminiAnalysisMixin:
    async def _extract_components_with_gemini(self, content: str, user_id: str = "default"):
        """Extract system components using Gemini (parity with OpenAI path). Returns (List[Component], raw_result)."""
        import re
        moderated_content = await self._apply_moderation_if_enabled(
            content=content,
            context="component_extraction",
            user_id=user_id
        )
        system_prompt = get_component_extraction_system_prompt()
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        async with self.gemini_client.aio as aio_client:
            if config:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=moderated_content,
                    config=config,
                )
            else:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=f"{system_prompt}\n\n{moderated_content}",
                )
        raw_result = response.text
        logger.info(f"LLM component extraction (Gemini) - Length: {len(raw_result)}, User: {user_id}")
        moderated_result = await self._apply_output_moderation_if_enabled(
            content=raw_result,
            context="component_extraction_result",
            user_id=user_id
        )
        result = None
        try:
            result = json.loads(moderated_result)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
            if json_match:
                try:
                    result = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass
        if result is None:
            try:
                from json_repair import repair_json
                result = json.loads(repair_json(moderated_result))
            except Exception:
                pass
        if result is None:
            raise ValueError("Gemini component extraction response was not valid JSON")
        components = [Component(**comp) for comp in result.get("components", [])]
        logger.info(
            "Components extracted with Gemini",
            {
                "component_count": len(components),
                "user_id": user_id,
            },
        )
        return components, raw_result

    async def _analyze_threats_with_gemini(self, components: List[Component], content: str, user_id: str = "default"):
        """Analyze threats using Gemini with STRIDE (parity with OpenAI). Returns (List[Threat], raw_result)."""
        import re
        moderated_content = await self._apply_moderation_if_enabled(
            content=content,
            context="threat_analysis",
            user_id=user_id
        )
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        system_prompt = get_stride_threat_system_prompt()
        user_prompt = prepare_stride_threat_user_prompt(components_text, moderated_content, max_content_length=3000)
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        async with self.gemini_client.aio as aio_client:
            if config:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=user_prompt,
                    config=config,
                )
            else:
                response = await aio_client.models.generate_content(
                    model="models/gemini-3.1-pro-preview",
                    contents=f"{system_prompt}\n\n{user_prompt}",
                )
        raw_result = response.text
        logger.info(f"LLM STRIDE threat analysis (Gemini) - Length: {len(raw_result)}, User: {user_id}")
        moderated_result = await self._apply_output_moderation_if_enabled(
            content=raw_result,
            context="threat_analysis_result",
            user_id=user_id
        )
        result = None
        try:
            result = json.loads(moderated_result)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
            if json_match:
                try:
                    result = json.loads(json_match.group(0))
                except json.JSONDecodeError:
                    pass
        if result is None:
            try:
                from json_repair import repair_json
                result = json.loads(repair_json(moderated_result))
            except Exception:
                pass
        if result is None:
            raise ValueError("Gemini threat analysis response was not valid JSON")
        threats = []
        for t in result.get("threats", []):
            threats.append(Threat(
                id=t.get("id", str(uuid.uuid4())),
                category=t.get("category", "Unknown"),
                title=t.get("title", "Security Threat"),
                description=t.get("description", ""),
                component=t.get("component"),
                likelihood=t.get("likelihood", "medium"),
                impact=t.get("impact", "medium"),
                mitigation=t.get("mitigation", ""),
                attack_vector=t.get("attack_vector"),
                affected_assets=t.get("affected_assets", []),
                model=t.get("model"),
                business_impact=t.get("business_impact"),
            ))
        return threats, raw_result

    async def _analyze_gaps_with_gemini(self, components: List[Component], content: str, user_id: str = "default") -> Dict[str, List[str]]:
        """Analyze security gaps using Gemini (parity with OpenAI)."""
        import re
        moderated_content = await self._apply_moderation_if_enabled(
            content=content,
            context="gap_analysis",
            user_id=user_id
        )
        components_text = "\n".join([f"- {comp.name} ({comp.type}): {comp.description}" for comp in components])
        system_prompt = get_gap_analysis_system_prompt()
        user_content = prepare_gap_analysis_user_prompt(components_text, moderated_content, max_content_length=2000)
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        try:
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=user_content,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{user_content}",
                    )
            raw_result = response.text
            logger.info(f"LLM gap analysis (Gemini) - Length: {len(raw_result)}, User: {user_id}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="gap_analysis_result",
                user_id=user_id
            )
            result = None
            try:
                result = json.loads(moderated_result)
            except json.JSONDecodeError:
                json_match = re.search(r'\{.*\}', moderated_result, re.DOTALL)
                if json_match:
                    try:
                        result = json.loads(json_match.group(0))
                    except json.JSONDecodeError:
                        pass
            if result is None:
                try:
                    from json_repair import repair_json
                    result = json.loads(repair_json(moderated_result))
                except Exception:
                    pass
            if result is not None:
                return {
                    "missing_information": result.get("missing_information", []),
                    "unclear_requirements": result.get("unclear_requirements", []),
                    "security_gaps": result.get("security_gaps", []),
                }
        except Exception as e:
            logger.error(f"Error analyzing gaps with Gemini: {e}")
        return {"missing_information": [], "unclear_requirements": [], "security_gaps": []}

    async def _generate_detailed_risk_analysis_with_gemini(self, finding_data: Dict[str, Any], components: List[Component], user_id: str = "default") -> Optional[Dict[str, Any]]:
        """Generate detailed risk analysis using Gemini (parity with OpenAI)."""
        import re
        components_text = "\n".join([f"- {c.name} ({c.type}): {c.description}" for c in components])
        system_prompt = get_detailed_risk_analysis_system_prompt()
        user_prompt = prepare_detailed_risk_analysis_user_prompt(finding_data, components_text)
        moderated_content = await self._apply_moderation_if_enabled(
            content=user_prompt,
            context="detailed_risk_analysis",
            user_id=user_id
        )
        config = None
        if genai_types:
            config = genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                max_output_tokens=64000,
            )
        try:
            async with self.gemini_client.aio as aio_client:
                if config:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=moderated_content,
                        config=config,
                    )
                else:
                    response = await aio_client.models.generate_content(
                        model="models/gemini-3.1-pro-preview",
                        contents=f"{system_prompt}\n\n{moderated_content}",
                    )
            raw_result = response.text
            logger.info(f"LLM detailed risk analysis (Gemini) - Length: {len(raw_result)}, User: {user_id}")
            moderated_result = await self._apply_output_moderation_if_enabled(
                content=raw_result,
                context="detailed_risk_analysis_result",
                user_id=user_id
            )
            cleaned = moderated_result.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.strip("`").replace("json", "", 1).strip()
            result = json.loads(cleaned)
            return result
        except json.JSONDecodeError:
            try:
                from json_repair import repair_json
                result = json.loads(repair_json(moderated_result))
                return result
            except Exception:
                pass
        except Exception as e:
            logger.error(f"Failed to generate detailed risk analysis with Gemini: {e}")
        return None

