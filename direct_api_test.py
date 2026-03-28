#!/usr/bin/env python3
"""
Direct API call to list Gemini models
"""
import os
import sys
import requests
import json

# Load environment
from dotenv import load_dotenv
load_dotenv()

# Get API key
api_key = os.getenv('GEMINI_API_KEY')
if not api_key:
    print("❌ GEMINI_API_KEY not found")
    sys.exit(1)

print("✅ API key loaded")

# Try different endpoints
endpoints = [
    "https://generativelanguage.googleapis.com/v1beta/models",
    "https://generativelanguage.googleapis.com/v1/models",
    "https://generativelanguage.googleapis.com/v1/models",
]

for endpoint in endpoints:
    print(f"\n🔍 Trying endpoint: {endpoint}")
    
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(endpoint, headers=headers, timeout=10)
        
        if response.status_code == 200:
            models_data = response.json()
            models = models_data.get('models', [])
            
            print(f"✅ Success! Found {len(models)} models")
            
            gemini_models = []
            for model in models:
                model_name = model.get('name', '')
                if 'gemini' in model_name.lower():
                    gemini_models.append(model_name)
                    print(f"  🤖 {model_name}")
            
            print(f"\n📊 Found {len(gemini_models)} Gemini models")
            
            # Look for specific patterns
            print("\n🔍 Looking for Gemini 3.x models...")
            for model_name in gemini_models:
                if any(x in model_name for x in ['3.0', '3.5', '3-']):
                    print(f"  ✅ {model_name}")
            
            print("\n🔍 Looking for Pro models...")
            for model_name in gemini_models:
                if 'pro' in model_name.lower():
                    print(f"  ✅ {model_name}")
            
            print("\n🔍 Looking for Flash models...")
            for model_name in gemini_models:
                if 'flash' in model_name.lower():
                    print(f"  ✅ {model_name}")
            
            # Show all model capabilities
            print("\n📋 Model details:")
            for model_name in gemini_models:
                model_info = next((m for m in models if m.get('name') == model_name), None)
                if model_info:
                    supported_methods = model_info.get('supportedGenerationMethods', [])
                    display_name = model_info.get('displayName', model_name)
                    description = model_info.get('description', '')
                    print(f"\n  📝 {model_name}")
                    print(f"     Display: {display_name}")
                    print(f"     Methods: {supported_methods}")
                    if description:
                        print(f"     Desc: {description[:100]}...")
            
            break  # Success, no need to try other endpoints
            
        else:
            print(f"❌ Failed with status {response.status_code}")
            print(f"Response: {response.text[:200]}...")
            
    except Exception as e:
        print(f"❌ Error: {e}")
