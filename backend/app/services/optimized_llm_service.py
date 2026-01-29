"""
Optimized LLM Service for One-Shot Analysis

Consolidates multiple LLM calls into single comprehensive analysis
"""

import json
import os
from typing import Any, Dict, List, Optional

from app.logging_config import get_logger
from app.models import Component, Finding, Priority, SourceType, Threat
from app.services.llm_service import LLMService

logger = get_logger(__name__)

class OptimizedLLMService:
    """Optimized LLM service that performs one-shot analysis"""
    
    def __init__(self, llm_service: LLMService):
        self.llm_service = llm_service
    
    async def perform_comprehensive_analysis(
        self, 
        content: str, 
        user_id: Optional[str] = None,
        context_chunks: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Perform complete security analysis in a single LLM call
        
        Returns:
            Dict containing:
            - components: List[Component]
            - threats: List[Threat] 
            - findings: List[Finding]
            - document_summary: Dict
            - analysis_metadata: Dict
        """
        
        # Format context chunks if provided
        context_text = ""
        if context_chunks:
            context_text = "\n\n### SECURITY CONTEXT (OWASP ASVS, Internal KB):\n"
            for i, chunk in enumerate(context_chunks[:8], 1):  # Limit to top 8 for token efficiency
                source_type = chunk.get('source_type', 'UNKNOWN')
                doc_title = chunk.get('title', 'Untitled')
                content_snippet = chunk.get('content', '')[:300]
                context_text += f"""
{i}. [{source_type}] {doc_title}
   Content: {content_snippet}...
"""
        
        system_prompt = """You are a Principal Application Security Engineer performing comprehensive security analysis. 

TASK: Perform complete security analysis in ONE response covering:
1. Component extraction
2. STRIDE threat modeling  
3. Security findings generation
4. Document summary

CRITICAL REQUIREMENTS:
- Use OWASP Top 10 2021 & 2025, ASVS Level 2/3, MITRE ATT&CK
- Focus on PRACTICAL exploits with step-by-step attack scenarios
- Include exact endpoints, file paths, CWE IDs
- Prioritize P0/P1 (exploitable) over P2/P3 (theoretical)

OUTPUT FORMAT: Valid JSON only with this exact structure:
{
  "components": [
    {
      "id": "unique_id",
      "name": "component_name", 
      "type": "database|api|auth|cache|frontend|etc",
      "description": "detailed description",
      "trust_boundary": "internal|external|dmz",
      "technologies": ["tech1", "tech2"],
      "data_classification": "public|internal|confidential|restricted"
    }
  ],
  "threats": [
    {
      "id": "unique_id",
      "category": "Spoofing|Tampering|Repudiation|Information Disclosure|Denial of Service|Elevation of Privilege",
      "title": "threat title",
      "description": "detailed threat scenario with attack steps",
      "component": "affected_component_name",
      "likelihood": "low|medium|high|very_high",
      "impact": "low|medium|high|critical", 
      "risk_score": "1-10",
      "mitigation": "specific mitigation steps",
      "attack_vector": "step-by-step attack scenario",
      "cwe_ids": ["CWE-123"],
      "mitre_techniques": ["T1234"]
    }
  ],
  "findings": [
    {
      "id": "unique_id",
      "title": "finding title",
      "description": "detailed finding with impact",
      "severity": "critical|high|medium|low",
      "priority": "P0|P1|P2|P3",
      "component": "affected_component",
      "recommendation": "specific actionable recommendation",
      "evidence": "specific evidence from document",
      "owasp_category": "A01|A02|etc",
      "cwe_ids": ["CWE-123"],
      "cvss_score": "0.0-10.0"
    }
  ],
  "document_summary": {
    "purpose": "document purpose",
    "scope": "analysis scope", 
    "key_components": ["comp1", "comp2"],
    "data_flows": ["flow1", "flow2"],
    "trust_boundaries": ["boundary1", "boundary2"],
    "existing_controls": ["control1", "control2"],
    "security_posture": "strong|moderate|weak"
  }
}"""

        user_prompt = f"""
### DOCUMENT CONTENT:
{content[:4000]}

{context_text}

### ANALYSIS INSTRUCTIONS:
1. Extract ALL system components with their types and trust boundaries
2. Generate comprehensive STRIDE threats for each component
3. Create actionable security findings focusing on exploitable vulnerabilities
4. Summarize document security posture

Focus on:
- PRACTICAL exploits (P0/P1) with exact attack steps
- Authorization bypasses, IDOR, injection flaws
- Business logic vulnerabilities and race conditions
- Configuration issues and credential exposure
- API security and SSRF vulnerabilities

Return valid JSON only."""

        try:
            # Use GPT-4o for reliability (GPT-5 has timeout issues)
            provider = "openai"  # Force GPT-4o for now
            
            logger.info(f"Making LLM request", {
                'provider': provider,
                'model': 'gpt-4o',
                'content_length': len(content),
                'context_length': len(context_text),
                'user_id': user_id
            })
            
            # Log prompt details for debugging
            logger.info(f"LLM request details", {
                'system_prompt_length': len(system_prompt),
                'user_prompt_length': len(user_prompt),
                'total_tokens_estimate': len(system_prompt) + len(user_prompt),
                'response_format': 'json_object',
                'max_tokens': 8000
            })
            
            # Always use GPT-4o for reliability
            logger.info(f"Using GPT-4o model")
            response = await self.llm_service.openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                max_completion_tokens=8000,
                temperature=0.1
            )
            
            raw_result = response.choices[0].message.content
            logger.info(f"One-shot LLM analysis completed", {
                'provider': provider,
                'response_length': len(raw_result),
                'user_id': user_id
            })
            
            # Verbose logging for debugging
            logger.info(f"Raw LLM response preview", {
                'response_preview': raw_result[:500] if raw_result else "EMPTY RESPONSE",
                'response_type': type(raw_result),
                'is_empty': not raw_result or raw_result.strip() == "",
                'starts_with_brace': raw_result.strip().startswith('{') if raw_result else False
            })
            
            # Check for empty response before JSON parsing
            if not raw_result or raw_result.strip() == "":
                logger.error("LLM returned empty response", {
                    'provider': provider,
                    'user_id': user_id,
                    'response': repr(raw_result)
                })
                raise ValueError("LLM returned empty response - no content to analyze")
            
            # Check if response looks like JSON
            if not raw_result.strip().startswith('{'):
                logger.error("LLM response is not JSON format", {
                    'provider': provider,
                    'user_id': user_id,
                    'response_preview': raw_result[:200],
                    'starts_with': raw_result[:10] if raw_result else "EMPTY"
                })
                raise ValueError(f"LLM response is not in JSON format. Response starts with: {raw_result[:50] if raw_result else 'EMPTY'}")
            
            # Parse and validate the response
            try:
                result = json.loads(raw_result)
                logger.info(f"JSON parsing successful", {
                    'keys_found': list(result.keys()) if isinstance(result, dict) else "Not a dict",
                    'components_count': len(result.get("components", [])),
                    'findings_count': len(result.get("findings", [])),
                    'threats_count': len(result.get("threats", []))
                })
            except json.JSONDecodeError as json_err:
                logger.error("JSON parsing failed", {
                    'error': str(json_err),
                    'error_position': getattr(json_err, 'pos', 'unknown'),
                    'response_preview': raw_result[:200],
                    'response_full': raw_result
                })
                raise
            
            # Convert to proper model objects
            components = [
                Component(**comp) for comp in result.get("components", [])
            ]
            
            threats = [
                Threat(**threat) for threat in result.get("threats", [])
            ]
            
            findings = []
            for finding_data in result.get("findings", []):
                # Map priority strings to enum
                priority_map = {
                    "P0": Priority.P0,
                    "P1": Priority.P1, 
                    "P2": Priority.P2,
                    "P3": Priority.P3
                }
                
                finding_dict = finding_data.copy()
                finding_dict['priority'] = priority_map.get(finding_dict.get('priority', 'P3'), Priority.P3)
                finding_dict['source_type'] = SourceType.INTERNAL_MANDATORY
                
                findings.append(Finding(**finding_dict))
            
            # Add performance metadata
            analysis_metadata = {
                "analysis_type": "one_shot_optimized",
                "llm_calls_required": 1,
                "llm_calls_saved": 3,  # Typically would be 4+ calls
                "token_efficiency": "high",
                "analysis_coverage": "comprehensive"
            }
            
            return {
                "components": components,
                "threats": threats, 
                "findings": findings,
                "document_summary": result.get("document_summary", {}),
                "analysis_metadata": analysis_metadata,
                "raw_output": raw_result
            }
            
        except Exception as e:
            logger.error(f"One-shot analysis failed: {e}", exc_info=True)
            
            # Create user-friendly error message
            error_msg = str(e)
            user_friendly_msg = "Analysis service temporarily unavailable"
            
            if "empty response" in error_msg.lower():
                user_friendly_msg = "The AI analysis service returned no results. Please try again in a few moments."
            elif "json" in error_msg.lower() or "format" in error_msg.lower():
                user_friendly_msg = "The AI analysis service encountered a formatting issue. Please try again."
            elif "temperature" in error_msg.lower():
                user_friendly_msg = "The AI model configuration needs adjustment. Please contact support."
            elif "rate" in error_msg.lower() or "limit" in error_msg.lower():
                user_friendly_msg = "Too many requests. Please wait a moment before trying again."
            elif "api" in error_msg.lower() or "key" in error_msg.lower():
                user_friendly_msg = "AI service authentication issue. Please check API configuration."
            else:
                user_friendly_msg = f"Analysis service issue: {error_msg[:100]}..."
            
            # Return empty results with user-friendly error info
            return {
                "components": [],
                "threats": [],
                "findings": [Finding(
                    id="analysis_error",
                    title="Analysis Service Temporarily Unavailable", 
                    description=user_friendly_msg,
                    severity="medium",  # Lower severity since it's a service issue
                    priority=Priority.P2,  # Lower priority for service issues
                    source_type=SourceType.INTERNAL_MANDATORY,
                    recommendation="Try uploading the document again in a few moments, or contact support if the issue persists."
                )],
                "document_summary": {
                    "executive_summary": "Analysis could not be completed due to a service issue.",
                    "key_findings": [],
                    "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "unknown"},
                    "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "unknown"}
                },
                "analysis_metadata": {
                    "error": error_msg,
                    "error_type": type(e).__name__,
                    "user_friendly": user_friendly_msg,
                    "retry_recommended": True
                },
                "raw_output": f"Analysis failed: {error_msg}"
            }
