"""
Component Extraction Service

Uses LLM to extract system components with deep understanding
"""

import json
from typing import Any, Dict, List
from datetime import datetime

from app.logging_config import get_logger
from app.models import Component
from app.services.llm_service import LLMService

logger = get_logger(__name__)

async def extract_components_comprehensive(
    llm_service: LLMService,
    content: str
) -> List[Component]:
    """
    Extract system components using LLM-based deep analysis
    
    Args:
        llm_service: LLM service instance
        content: Document content
        
    Returns:
        List of Component objects
    """
    logger.info("Starting comprehensive component extraction")
    
    prompt = f"""
    Analyze the following document and extract all system components with detailed information.
    
    Document Content:
    {content[:6000]}
    
    Extract:
    1. All technical components (databases, APIs, services, frontends, etc.)
    2. Infrastructure components (load balancers, firewalls, caches, etc.)
    3. Security components (authentication, authorization, encryption, etc.)
    4. Data components (data stores, message queues, etc.)
    5. External integrations and third-party services
    6. AI/ML components (LLMs, machine learning models, training pipelines, etc.)
    
    For each component, provide:
    - Name
    - Type (frontend, backend, database, cache, queue, auth, api, infrastructure, ai, llm, ml, etc.)
    - Description
    - Technologies used
    - Trust boundary
    - Data classification level
    - Security controls mentioned
    
    Return a JSON object with this structure:
    {{
        "components": [
            {{
                "id": "unique_id",
                "name": "Component Name",
                "type": "component_type",
                "description": "Detailed description",
                "technologies": ["tech1", "tech2"],
                "trust_boundary": "internal|external|dmz|secure_zone",
                "data_classification": "public|internal|confidential|restricted",
                "security_controls": ["control1", "control2"],
                "interfaces": ["interface1", "interface2"],
                "dependencies": ["dep1", "dep2"]
            }}
        ]
    }}
    """
    
    try:
        response = await llm_service.openai_client.chat.completions.create(
            model="gpt-5.1",
            messages=[
                {
                    "role": "system",
                    "content": "You are a systems architect expert. Extract detailed component information from technical documents. Always respond with valid JSON."
                },
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        components = []
        
        for comp_data in result.get("components", []):
            component = Component(
                id=comp_data.get("id", f"comp-{len(components)}"),
                name=comp_data.get("name", "Unknown Component"),
                type=comp_data.get("type", "system"),
                description=comp_data.get("description", ""),
                technologies=comp_data.get("technologies", []),
                trust_boundary=comp_data.get("trust_boundary", "internal"),
                data_classification=comp_data.get("data_classification", "internal"),
                security_controls=comp_data.get("security_controls", []),
                interfaces=comp_data.get("interfaces", []),
                dependencies=comp_data.get("dependencies", [])
            )
            components.append(component)
        
        logger.info(f"Extracted {len(components)} components using LLM analysis")
        return components
        
    except Exception as e:
        logger.error(f"Component extraction failed: {e}")
        # Fallback to basic extraction
        return [
            Component(
                id="comp-1",
                name="Application System",
                type="system",
                description="Main application system",
                trust_boundary="internal"
            )
        ]
