#!/usr/bin/env python3
"""
Test gpt-5-mini with a more substantial request
"""

import asyncio
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI

# Load environment variables
load_dotenv()

async def test_gpt5_mini():
    """Test gpt-5-mini with a more substantial request"""
    
    # Get API key from environment
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("❌ No OpenAI API key found in environment")
        return
    
    client = AsyncOpenAI(api_key=api_key)
    
    print("🧪 Testing gpt-5-mini with security analysis request...")
    
    try:
        response = await client.chat.completions.create(
            model="gpt-5-mini",
            messages=[
                {"role": "user", "content": "Say hello"}
            ],
            max_completion_tokens=50
        )
        
        print(f"📊 Response info:")
        print(f"  - Choices: {len(response.choices)}")
        if response.choices:
            print(f"  - Content: '{response.choices[0].message.content}'")
            print(f"  - Role: {response.choices[0].message.role}")
            print(f"  - Finish reason: {response.choices[0].finish_reason}")
        print(f"  - Usage: {response.usage}")
        
        result = response.choices[0].message.content if response.choices else "No response"
        print(f"✅ gpt-5-mini Response:\n{result}")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_gpt5_mini())
