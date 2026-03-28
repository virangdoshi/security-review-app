#!/usr/bin/env python3
"""
List all available Gemini models using the working client format
"""
import os
import sys
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

try:
    import google.genai as genai
    from dotenv import load_dotenv
    
    # Load environment
    load_dotenv()
    
    # Get API key
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not found")
        sys.exit(1)
    
    print("✅ API key loaded")
    
    # Create client
    client = genai.Client(api_key=api_key)
    print("✅ Client created")
    
    # List models
    print("\n📋 Listing all available models...")
    models = client.models.list()
    
    gemini_models = []
    for model in models:
        model_name = model.name
        if 'gemini' in model_name.lower():
            gemini_models.append(model_name)
            print(f"  🤖 {model_name}")
    
    print(f"\n📊 Found {len(gemini_models)} Gemini models")
    
    # Show current model in use
    current_model = os.getenv('DEFAULT_LLM_MODEL', 'not set')
    print(f"\n🎯 Current model in use: {current_model}")
    
    if current_model in gemini_models:
        print(f"✅ {current_model} is available and working!")
    else:
        print(f"❌ {current_model} not found in available models")
    
    # Show all 3.x models
    print("\n🔍 Gemini 3.x models:")
    for model_name in gemini_models:
        if '3' in model_name:
            print(f"  ✅ {model_name}")
    
    # Show all Pro models  
    print("\n🔍 Gemini Pro models:")
    for model_name in gemini_models:
        if 'pro' in model_name.lower():
            print(f"  ✅ {model_name}")
            
    # Show all Flash models
    print("\n🔍 Gemini Flash models:")
    for model_name in gemini_models:
        if 'flash' in model_name.lower():
            print(f"  ✅ {model_name}")

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
