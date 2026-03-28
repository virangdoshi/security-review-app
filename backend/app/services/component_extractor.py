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
    logger.info("=== STARTING COMPREHENSIVE COMPONENT EXTRACTION ===")
    logger.info(f"LLMService default provider: {llm_service.default_provider}")
    logger.info(f"LLMService default model: {llm_service.default_model}")
    logger.info(f"Content length: {len(content)} characters")
    logger.info(f"Content preview: {content[:200]}...")
    
    try:
        # Use the provider-agnostic extract_components method from LLMService
        # This will automatically route to the configured provider (OpenAI, Gemini, etc.)
        logger.info("Calling llm_service.extract_components()", {
            "content_length": len(content),
            "content_preview": content[:500] + "..." if len(content) > 500 else content,
        })

        result = await llm_service.extract_components(content)

        # Support both (components, raw_result) and components-only return shapes
        if isinstance(result, tuple) and len(result) == 2:
            components, raw_result = result
        else:
            components = result
            raw_result = None
        
        logger.info(
            "✅ SUCCESS: LLM component extraction completed",
            {
                "provider": getattr(llm_service, "default_provider", None),
                "model": getattr(llm_service, "default_model", None),
                "component_count": len(components),
                "raw_result_length": len(raw_result) if raw_result else 0,
            },
        )
        if raw_result:
            logger.debug(
                "Component extraction raw LLM output preview",
                {
                    "provider": getattr(llm_service, "default_provider", None),
                    "preview": raw_result[:500] + "..." if len(raw_result) > 500 else raw_result,
                },
            )
        
        return components
        
    except Exception as e:
        logger.error(f"❌ COMPONENT EXTRACTION FAILED: {e}")
        logger.error(f"Exception type: {type(e).__name__}")
        logger.error(f"Exception details: {str(e)}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        
        # Fallback to basic extraction
        logger.warning("Using fallback component extraction")
        return [
            Component(
                id="comp-1",
                name="Application System",
                type="system",
                description="Main application system",
                trust_boundary="internal"
            )
        ]
