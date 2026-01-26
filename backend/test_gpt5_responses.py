#!/usr/bin/env python3
"""
Test gpt-5-mini with the correct Responses API
"""

import os

from dotenv import load_dotenv
from openai import OpenAI

# Load environment variables
load_dotenv()

def test_gpt5_mini_responses_api():
    """Test gpt-5-mini with the Responses API"""
    
    # Get API key from environment
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("❌ No OpenAI API key found in environment")
        return
    
    client = OpenAI(api_key=api_key)
    
    print("🧪 Testing gpt-5-mini with Responses API...")
    
    try:
        response = client.responses.create(
            model="gpt-5-mini",
            input=[
                {"role": "developer", "content": "You are a cybersecurity expert. Provide brief, professional security analysis."},
                {"role": "user", "content": "Analyze this security finding: 'Application uses hardcoded API keys in source code'. What are the risks and recommendations?"}
            ],
            reasoning={
                "effort": "medium"
            }
        )
        
        print(f"📊 Response info:")
        print(f"  - Output items: {len(response.output)}")
        print(f"  - Usage: {response.usage}")
        
        # Extract model's text output
        output_text = ""
        reasoning_summary = ""
        
        for item in response.output:
            if hasattr(item, "type") and item.type == "reasoning":
                if hasattr(item, "summary"):
                    for summary_item in item.summary:
                        if hasattr(summary_item, "text"):
                            reasoning_summary += summary_item.text
            elif hasattr(item, "content"):
                for content in item.content:
                    if hasattr(content, "text"):
                        output_text += content.text
        
        print(f"\n🧠 Reasoning Summary:")
        print(reasoning_summary)
        
        print(f"\n✅ Model Output:")
        print(output_text)
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_gpt5_mini_responses_api()
