"""
Centralized prompt management system for LLM services.

This module provides unified access to all prompt templates across
different analysis types and LLM providers.
"""

from .base_prompts import render_template
from .security_prompts import (
    get_security_analysis_prompt,
    get_component_extraction_prompt,
    get_gap_analysis_prompt,
    get_risk_analysis_prompt,
    prepare_component_extraction_user_prompt,
    prepare_security_analysis_user_prompt,
    prepare_gap_analysis_user_prompt,
    prepare_risk_analysis_user_prompt
)
from .threat_modeling_prompts import (
    get_stride_threat_prompt,
    get_pasta_threat_prompt,
    get_dread_threat_prompt,
    prepare_stride_threat_user_prompt
)
from .compliance_prompts import (
    get_nist_assessment_prompt,
    get_cis_assessment_prompt,
    get_owasp_assessment_prompt
)

__all__ = [
    # Template utilities
    "render_template",
    
    # Security prompts
    "get_security_analysis_prompt",
    "get_component_extraction_prompt", 
    "get_gap_analysis_prompt",
    "get_risk_analysis_prompt",
    "prepare_component_extraction_user_prompt",
    "prepare_security_analysis_user_prompt",
    "prepare_gap_analysis_user_prompt",
    "prepare_risk_analysis_user_prompt",
    
    # Threat modeling prompts
    "get_stride_threat_prompt",
    "get_pasta_threat_prompt",
    "get_dread_threat_prompt",
    "prepare_stride_threat_user_prompt",
    
    # Compliance prompts
    "get_nist_assessment_prompt",
    "get_cis_assessment_prompt",
    "get_owasp_assessment_prompt",
]
