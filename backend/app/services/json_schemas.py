"""
Centralized JSON schemas for structured outputs across all LLM services.
Defines response schemas for OpenAI Structured Outputs and Gemini API.
"""

from typing import Dict, Any, List

# Component Extraction Schema
COMPONENT_EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "components": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "type": {"type": "string"},
                    "description": {"type": "string"},
                    "technologies": {
                        "type": "array",
                        "items": {"type": "string"}
                    },
                    "dependencies": {
                        "type": "array",
                        "items": {"type": "string"}
                    }
                },
                "required": ["name", "type", "description"]
            }
        }
    },
    "required": ["components"]
}

# STRIDE Threat Modeling Schema
STRIDE_THREAT_SCHEMA = {
    "type": "object",
    "properties": {
        "threats": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "stride_category": {
                        "type": "string",
                        "enum": ["Spoofing", "Tampering", "Repudiation", "Information Disclosure", "Denial of Service", "Elevation of Privilege"]
                    },
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "likelihood": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "very_high"]
                    },
                    "impact": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "critical"]
                    },
                    "risk_score": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 10
                    },
                    "mitigation": {"type": "string"},
                    "attack_vector": {"type": "string"},
                    "affected_assets": {
                        "type": "array",
                        "items": {"type": "string"}
                    },
                    "business_impact": {"type": "string"},
                    "prerequisites": {
                        "type": "array",
                        "items": {"type": "string"}
                    },
                    "detection_methods": {
                        "type": "array",
                        "items": {"type": "string"}
                    }
                },
                "required": ["id", "stride_category", "title", "description", "likelihood", "impact", "risk_score", "mitigation", "attack_vector", "affected_assets", "business_impact", "prerequisites", "detection_methods"]
            }
        }
    },
    "required": ["threats"]
}

# Severity factors: elicited from the LLM, scored deterministically in Python
# by app.services.review.severity_scoring. Each value is 1..5.
SEVERITY_FACTORS_SCHEMA = {
    "type": "object",
    "properties": {
        "likelihood": {"type": "integer", "minimum": 1, "maximum": 5},
        "impact": {"type": "integer", "minimum": 1, "maximum": 5},
        "exposure": {"type": "integer", "minimum": 1, "maximum": 5},
        "data_sensitivity": {"type": "integer", "minimum": 1, "maximum": 5},
        "rationale": {"type": "string"}
    },
    "required": ["likelihood", "impact", "exposure", "data_sensitivity"]
}

# Evidence citation: the model MUST quote a verbatim span from the design
# document and (best-effort) identify the chunk it came from. The verifier
# pass in app.services.review.evidence_verifier enforces this.
EVIDENCE_CITATION_SCHEMA = {
    "type": "object",
    "properties": {
        "quote": {
            "type": "string",
            "description": "Verbatim span copied from the design document. Must be at least 25 characters."
        },
        "chunk_id": {"type": "string"},
        "doc_id": {"type": "string"},
        "char_start": {"type": "integer", "minimum": 0},
        "char_end": {"type": "integer", "minimum": 0}
    },
    "required": ["quote"]
}

# Security Analysis Schema
SECURITY_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "severity": {
                        "type": "string",
                        "enum": ["critical", "high", "medium", "low"]
                    },
                    "priority": {
                        "type": "string",
                        "enum": ["P0", "P1", "P2", "P3"]
                    },
                    "category": {"type": "string"},
                    "owasp_category": {"type": "string"},
                    "cwe_id": {"type": "string"},
                    "cvss_score": {
                        "type": "number",
                        "minimum": 0.0,
                        "maximum": 10.0
                    },
                    "affected_components": {
                        "type": "array",
                        "items": {"type": "string"}
                    },
                    # Legacy free-text evidence. Kept for back-compat with
                    # older analyzer paths; new pipelines populate
                    # ``evidence_citations`` below.
                    "evidence": {"type": "string"},
                    "evidence_citations": {
                        "type": "array",
                        "items": EVIDENCE_CITATION_SCHEMA,
                        "description": "Verbatim quotes from the document that justify this finding."
                    },
                    "severity_factors": SEVERITY_FACTORS_SCHEMA,
                    "recommendation": {"type": "string"},
                    "mitigation_id": {
                        "type": "string",
                        "description": "Id from app.services.review.mitigation_catalog. Set by the pipeline when omitted by the LLM."
                    },
                    "attack_vector": {"type": "string"},
                    "business_impact": {"type": "string"},
                    "remediation_complexity": {
                        "type": "string",
                        "enum": ["low", "medium", "high"]
                    },
                    "ai_related": {"type": "boolean"}
                },
                "required": [
                    "id", "title", "description", "severity", "priority",
                    "category", "affected_components", "recommendation",
                    "evidence_citations", "severity_factors", "ai_related"
                ]
            }
        }
    },
    "required": ["findings"]
}

# Gap Analysis Schema
GAP_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "missing_information": {
            "type": "array",
            "items": {"type": "string"}
        },
        "unclear_requirements": {
            "type": "array",
            "items": {"type": "string"}
        },
        "security_gaps": {
            "type": "array",
            "items": {"type": "string"}
        },
        "recommendations": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": ["missing_information", "unclear_requirements", "security_gaps", "recommendations"]
}

# Risk Analysis Schema
RISK_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "risk_id": {"type": "string"},
        "overall_risk_score": {
            "type": "integer",
            "minimum": 1,
            "maximum": 10
        },
        "risk_level": {
            "type": "string",
            "enum": ["low", "medium", "high", "critical"]
        },
        "business_impact": {"type": "string"},
        "likelihood": {
            "type": "string",
            "enum": ["rare", "unlikely", "possible", "likely", "certain"]
        },
        "impact_assessment": {"type": "string"},
        "mitigation_priority": {
            "type": "string",
            "enum": ["immediate", "high", "medium", "low"]
        },
        "recommended_actions": {
            "type": "array",
            "items": {"type": "string"}
        },
        "affected_assets": {
            "type": "array",
            "items": {"type": "string"}
        },
        "threat_actors": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": ["risk_id", "overall_risk_score", "risk_level", "business_impact", "likelihood", "impact_assessment", "mitigation_priority", "recommended_actions", "affected_assets", "threat_actors"]
}

# Document Classification Schema
DOCUMENT_CLASSIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "document_type": {
            "type": "string",
            "enum": ["architecture", "security", "compliance", "technical", "business", "other"]
        },
        "confidence_score": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0
        },
        "key_topics": {
            "type": "array",
            "items": {"type": "string"}
        },
        "security_relevance": {
            "type": "string",
            "enum": ["high", "medium", "low"]
        },
        "summary": {"type": "string"},
        "stakeholders": {
            "type": "array",
            "items": {"type": "string"}
        },
        "key_findings": {
            "type": "array",
            "items": {"type": "string"}
        }
    },
    "required": ["document_type", "confidence_score", "key_topics", "security_relevance", "summary", "stakeholders", "key_findings"]
}

# Compliance Assessment Schema
COMPLIANCE_ASSESSMENT_SCHEMA = {
    "type": "object",
    "properties": {
        "framework": {"type": "string"},
        "control_id": {"type": "string"},
        "control_title": {"type": "string"},
        "compliance_status": {
            "type": "string",
            "enum": ["compliant", "non_compliant", "partial", "not_assessed"]
        },
        "findings": {
            "type": "array",
            "items": {"type": "string"}
        },
        "gaps": {
            "type": "array",
            "items": {"type": "string"}
        },
        "recommendations": {
            "type": "array",
            "items": {"type": "string"}
        },
        "evidence": {
            "type": "array",
            "items": {"type": "string"}
        },
        "risk_level": {
            "type": "string",
            "enum": ["low", "medium", "high", "critical"]
        }
    },
    "required": ["framework", "control_id", "control_title", "compliance_status", "findings", "gaps", "recommendations", "evidence", "risk_level"]
}

# Schema mapping for different operations
SCHEMA_MAPPING = {
    "extract_components": COMPONENT_EXTRACTION_SCHEMA,
    "analyze_threats": STRIDE_THREAT_SCHEMA,
    "analyze_security": SECURITY_ANALYSIS_SCHEMA,
    "analyze_gaps": GAP_ANALYSIS_SCHEMA,
    "detailed_risk_analysis": RISK_ANALYSIS_SCHEMA,
    "classify_document": DOCUMENT_CLASSIFICATION_SCHEMA,
    "compliance_assessment": COMPLIANCE_ASSESSMENT_SCHEMA
}

def get_schema_for_operation(operation: str) -> Dict[str, Any]:
    """Get JSON schema for a specific operation."""
    return SCHEMA_MAPPING.get(operation, SECURITY_ANALYSIS_SCHEMA)

def create_openai_structured_output(operation: str) -> Dict[str, Any]:
    """Create OpenAI structured output configuration for an operation."""
    schema = get_schema_for_operation(operation)
    return {
        "type": "json_schema",
        "json_schema": {
            "name": f"{operation}_response",
            "schema": schema,
            "strict": True
        }
    }

def create_gemini_schema_config(operation: str) -> Dict[str, Any]:
    """Create Gemini schema configuration for an operation."""
    schema = get_schema_for_operation(operation)
    return {
        "response_mime_type": "application/json",
        "response_json_schema": schema
    }
