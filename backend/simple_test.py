#!/usr/bin/env python3
"""
Simple test to check OpenAI models
"""

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

# Load environment variables
load_dotenv()

async def test_models():
    """Test different model names"""
    
    # Get API key from environment
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("❌ No OpenAI API key found in environment")
        return
    
    client = AsyncOpenAI(api_key=api_key)
    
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
            
            # Simple test request - use max_completion_tokens for gpt-5-mini
            if model_name == "gpt-5-mini":
                response = await client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant."},
                        {"role": "user", "content": "Say 'Hello' in one word."}
                    ],
                    max_completion_tokens=10
                )
            else:
                response = await client.chat.completions.create(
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
    asyncio.run(test_models())
