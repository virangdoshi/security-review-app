#!/usr/bin/env python3
"""
Test script to list all available Gemini models using existing app credentials
"""
import os
import sys
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Import the existing LLM service to use its configured client
try:
    from app.services.llm_service import LLMService
    from app.logging_config import get_logger
    
    logger = get_logger(__name__)
    
    print("🔧 Initializing LLM service with existing configuration...")
    
    # Create LLM service instance
    llm_service = LLMService()
    
    if not llm_service.gemini_client:
        print("❌ Gemini client not initialized")
        sys.exit(1)
    
    print("✅ Gemini client initialized successfully")
    
    # Try to list models using the client
    print("\n📋 Attempting to list available models...")
    
    try:
        # Use the client's models.list() method
        models = llm_service.gemini_client.models.list()
        
        print(f"✅ Successfully retrieved {len(models)} models")
        
        gemini_models = []
        for model in models:
            model_name = model.name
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
        
        # Test specific model names that might work
        print("\n🧪 Testing common model name patterns...")
        test_patterns = [
            "gemini-3.0-pro",
            "gemini-3-pro", 
            "gemini-3.5-pro",
            "gemini-3.5-flash",
            "gemini-3-flash",
            "gemini-3.1-pro-preview",
            "gemini-2.5-flash",
            "gemini-2.0-flash-exp",
            "gemini-1.5-pro",
            "gemini-1.5-flash",
            "gemini-pro",
            "gemini-pro-vision"
        ]
        
        for pattern in test_patterns:
            matching_models = [m for m in gemini_models if pattern in m]
            if matching_models:
                print(f"  ✅ {pattern} -> {matching_models}")
            else:
                print(f"  ❌ {pattern} -> NOT FOUND")
                
    except Exception as e:
        print(f"❌ Error listing models: {e}")
        import traceback
        traceback.print_exc()

except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure the backend modules are available")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
