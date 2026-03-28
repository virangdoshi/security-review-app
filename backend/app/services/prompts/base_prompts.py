"""
Base prompt templates and utilities for centralized prompt management.

Provides common template rendering functionality and shared prompt components.
"""

import re
from typing import Dict, Any, List
from string import Template


def render_template(template_str: str, variables: Dict[str, Any]) -> str:
    """
    Render a template string with provided variables.
    
    Supports both Python string.Template and simple variable substitution.
    
    Args:
        template_str: Template string with placeholders
        variables: Dictionary of variables to substitute
        
    Returns:
        Rendered template string
    """
    try:
        # Try Python Template first (safer)
        template = Template(template_str)
        return template.substitute(variables)
    except KeyError as e:
        # Fallback to simple string replacement for missing variables
        result = template_str
        for key, value in variables.items():
            result = result.replace(f"{{{key}}}", str(value))
        return result


def format_components_list(components: List[Dict[str, Any]]) -> str:
    """
    Format a list of components into a readable string.
    
    Args:
        components: List of component dictionaries
        
    Returns:
        Formatted string representation
    """
    if not components:
        return "No components detected"
    
    lines = []
    for comp in components:
        if isinstance(comp, dict):
            name = comp.get('name', 'Unknown')
            comp_type = comp.get('type', 'unknown')
            description = comp.get('description', 'No description')
            lines.append(f"- {name} ({comp_type}): {description}")
        else:
            # Handle Component objects
            lines.append(f"- {comp.name} ({comp.type}): {comp.description}")
    
    return "\n".join(lines)


def truncate_content(content: str, max_length: int = 4000, suffix: str = "\n\n[Document truncated for length; analyze above thoroughly.]") -> str:
    """
    Truncate content to specified length with optional suffix.
    
    Args:
        content: Content to truncate
        max_length: Maximum length before truncation
        suffix: Suffix to add when truncated
        
    Returns:
        Truncated content
    """
    if len(content) <= max_length:
        return content
    
    return content[:max_length] + suffix


def clean_whitespace(text: str) -> str:
    """
    Clean up excessive whitespace in text.
    
    Args:
        text: Text to clean
        
    Returns:
        Cleaned text
    """
    # Replace multiple newlines with single newline
    text = re.sub(r'\n\s*\n\s*\n', '\n\n', text)
    # Replace multiple spaces with single space
    text = re.sub(r' +', ' ', text)
    # Clean up leading/trailing whitespace
    return text.strip()


# Common prompt components
SYSTEM_PREFIXES = {
    "security_expert": "You are a cybersecurity expert specializing in",
    "risk_analyst": "You are a Senior Security Risk Analyst with expertise in",
    "threat_modeler": "You are a cybersecurity expert specializing in threat modeling.",
    "compliance_analyst": "You are a compliance expert specializing in",
    "gap_analyst": "You are a cybersecurity expert specializing in gap analysis.",
    "architecture_analyst": "You are a cybersecurity expert specializing in system architecture analysis."
}

ANALYSIS_REQUIREMENTS = {
    "detailed": {
        "focus": "Provide comprehensive, detailed analysis with specific technical depth.",
        "evidence": "Include specific evidence and references from the provided context.",
        "actionability": "Ensure all findings have specific, actionable recommendations."
    },
    "executive": {
        "focus": "Focus on business impact and risk prioritization.",
        "clarity": "Use clear, non-technical language suitable for stakeholders.",
        "prioritization": "Prioritize findings by business risk and impact."
    },
    "technical": {
        "focus": "Provide deep technical analysis with implementation details.",
        "specificity": "Include specific technical controls and implementation steps.",
        "completeness": "Cover all technical aspects and potential attack vectors."
    }
}

OUTPUT_FORMATS = {
    "structured": {
        "prefix": "Provide structured analysis with clear sections.",
        "sections": "Include sections for findings, recommendations, and next steps."
    },
    "concise": {
        "prefix": "Provide concise, focused analysis.",
        "brevity": "Be direct and to the point, avoiding unnecessary elaboration."
    },
    "comprehensive": {
        "prefix": "Provide comprehensive analysis covering all aspects.",
        "thoroughness": "Ensure complete coverage of all relevant factors."
    }
}


def build_system_prompt(
    role: str,
    expertise: str = "",
    requirements: str = "detailed",
    output_format: str = "structured"
) -> str:
    """
    Build a system prompt from common components.
    
    Args:
        role: Role from SYSTEM_PREFIXES
        expertise: Additional expertise description
        requirements: Analysis requirements type
        output_format: Output format type
        
    Returns:
        Complete system prompt
    """
    prefix = SYSTEM_PREFIXES.get(role, f"You are an expert specializing in {expertise}.")
    if expertise:
        prefix = f"{prefix} {expertise}"
    
    req_info = ANALYSIS_REQUIREMENTS.get(requirements, ANALYSIS_REQUIREMENTS["detailed"])
    format_info = OUTPUT_FORMATS.get(output_format, OUTPUT_FORMATS["structured"])
    
    prompt_parts = [
        prefix,
        req_info["focus"],
        format_info["prefix"]
    ]
    
    # Add additional requirements if available
    if "evidence" in req_info:
        prompt_parts.append(req_info["evidence"])
    if "sections" in format_info:
        prompt_parts.append(format_info["sections"])
    
    return " ".join(prompt_parts)
