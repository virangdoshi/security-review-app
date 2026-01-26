#!/usr/bin/env python3
"""
Test script to check available OpenAI models and test gpt-5-mini
"""

import sys
from pathlib import Path

# Add the backend directory to the path
sys.path.append(str(Path(__file__).parent))

from app.logging_config import get_logger
from app.services.llm_service import LLMService

logger = get_logger(__name__)

async def test_models():
    """Test different model names to find what works"""
    
    # Initialize LLM service
    llm_service = LLMService()
    
    if not llm_service.openai_client:
        print("❌ OpenAI client not initialized")
        return
    
    # Test different model names
    models_to_test = [
        "gpt-5-mini",
        "gpt-4o-mini", 
        "gpt-4-mini",
        "gpt-3.5-turbo",
        "gpt-4o",
        "gpt-4"
    ]
    
    print("🧪 Testing different model names...")
    
    for model_name in models_to_test:
        try:
            print(f"\n📝 Testing model: {model_name}")
            
            # Simple test request
            response = await llm_service.openai_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant."},
                    {"role": "user", "content": "Say 'Hello' in one word."}
                ],
                max_tokens=10
            )
            
            result = response.choices[0].message.content if response.choices else "No response"
            print(f"✅ {model_name}: {result}")
            
        except Exception as e:
            error_msg = str(e)
            if "does not exist" in error_msg.lower() or "not found" in error_msg.lower():
                print(f"❌ {model_name}: Model not found")
            elif "temperature" in error_msg.lower():
                print(f"⚠️  {model_name}: Temperature issue - {error_msg}")
            else:
                print(f"❌ {model_name}: {error_msg}")

if __name__ == "__main__":
    import asyncio
    
    print("🔍 Testing OpenAI models...")
    asyncio.run(test_models())
