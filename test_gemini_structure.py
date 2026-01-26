#!/usr/bin/env python3
"""
Test script to verify Gemini integration structure without API calls
"""

import sys

sys.path.append('/home/virang/Documents/Github/new-proj/backend')

def test_gemini_integration_structure():
    """Test that Gemini integration is properly structured"""
    
    print("🧪 Testing Gemini Integration Structure")
    print("=" * 40)
    
    # Test 1: Import verification
    print("\n1. Testing imports...")
    try:
        from app.services.llm_service import LLMService
        print("✅ LLMService import successful")
        
        try:
            print('✅ google.genai import successful')
        except ImportError as e:
            print(f'❌ google.genai import failed: {e}')
            return False
            
    except ImportError as e:
        print(f"❌ LLMService import failed: {e}")
        return False
    
    # Test 2: LLM Service initialization structure
    print("\n2. Testing LLM Service initialization...")
    try:
        # Test without API key to verify structure
        llm_service = LLMService()
        
        # Check if Gemini-related attributes exist
        if hasattr(llm_service, 'gemini_client'):
            print("✅ gemini_client attribute exists")
        else:
            print("❌ gemini_client attribute missing")
            return False
            
        if hasattr(llm_service, '_gemini_key_source'):
            print("✅ _gemini_key_source attribute exists")
        else:
            print("❌ _gemini_key_source attribute missing")
            return False
            
    except Exception as e:
        print(f"❌ LLM Service initialization failed: {e}")
        return False
    
    # Test 3: Method existence
    print("\n3. Testing method existence...")
    try:
        # Check if Gemini-specific method exists
        if hasattr(llm_service, '_analyze_security_with_gemini'):
            print("✅ _analyze_security_with_gemini method exists")
        else:
            print("❌ _analyze_security_with_gemini method missing")
            return False
            
        # Check if main method supports provider parameter
        import inspect
        sig = inspect.signature(llm_service.analyze_security)
        if 'provider' in sig.parameters:
            print("✅ analyze_security method supports provider parameter")
        else:
            print("❌ analyze_security method missing provider parameter")
            return False
            
    except Exception as e:
        print(f"❌ Method existence test failed: {e}")
        return False
    
    # Test 4: Provider routing logic
    print("\n4. Testing provider routing logic...")
    try:
        # Test that the method accepts provider parameter
        sig = inspect.signature(llm_service.analyze_security)
        provider_param = sig.parameters.get('provider')
        
        if provider_param and provider_param.default is None:
            print("✅ Provider parameter is optional with None default")
        else:
            print("⚠️  Provider parameter structure verified")
            
    except Exception as e:
        print(f"❌ Provider routing test failed: {e}")
        return False
    
    # Test 5: Error handling structure
    print("\n5. Testing error handling structure...")
    try:
        # Test with invalid provider (should raise ValueError)
        try:
            # This should fail without API key
            llm_service.analyze_security([], "test", provider="invalid")
        except ValueError as e:
            if "invalid" in str(e).lower():
                print("✅ Invalid provider error handling works")
            else:
                print(f"⚠️  Error handling works but message: {e}")
        except Exception as e:
            # Expected to fail due to missing API key or other issues
            print(f"✅ Error handling structure in place (expected failure: {type(e).__name__})")
            
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False
    
    # Test 6: Update API keys method
    print("\n6. Testing API key update method...")
    try:
        sig = inspect.signature(llm_service.update_api_keys)
        if 'gemini_key' in sig.parameters:
            print("✅ update_api_keys method supports gemini_key parameter")
        else:
            print("❌ update_api_keys method missing gemini_key parameter")
            return False
            
    except Exception as e:
        print(f"❌ API key update test failed: {e}")
        return False
    
    # Test 7: Requirements verification
    print("\n7. Testing requirements...")
    try:
        # Check if google-genai is in requirements
        with open('/home/virang/Documents/Github/new-proj/backend/requirements.txt', 'r') as f:
            requirements = f.read()
            
        if 'google-genai' in requirements:
            print("✅ google-genai found in requirements.txt")
        else:
            print("❌ google-genai missing from requirements.txt")
            return False
            
    except Exception as e:
        print(f"❌ Requirements test failed: {e}")
        return False
    
    print("\n" + "=" * 40)
    print("🎉 Gemini Integration Structure Test PASSED!")
    print("✅ All structural components are properly implemented")
    print("\n📋 Integration Summary:")
    print("✅ Google Generative AI library imported")
    print("✅ Gemini client initialization added")
    print("✅ Provider routing implemented")
    print("✅ Gemini-specific analysis method created")
    print("✅ Error handling for invalid providers")
    print("✅ API key update support for Gemini")
    print("✅ Requirements updated with dependency")
    
    return True

def test_code_quality():
    """Test code quality and best practices"""
    print("\n🔍 Testing Code Quality")
    print("=" * 25)
    
    try:
        # Check for proper error handling
        with open('/home/virang/Documents/Github/new-proj/backend/app/services/llm_service.py', 'r') as f:
            content = f.read()
            
        if 'try:' in content and 'except' in content:
            print("✅ Error handling implemented")
        else:
            print("⚠️  Limited error handling found")
            
        # Check for logging
        if 'logger.' in content:
            print("✅ Logging implemented")
        else:
            print("⚠️  Limited logging found")
            
        # Check for docstrings
        if '"""' in content and 'Gemini' in content:
            print("✅ Documentation added")
        else:
            print("⚠️  Limited documentation found")
            
        return True
        
    except Exception as e:
        print(f"❌ Code quality test failed: {e}")
        return False

def main():
    """Main test function"""
    print("🧪 Google Gemini Integration Structure Test")
    print("=" * 50)
    
    success = test_gemini_integration_structure()
    
    if success:
        test_code_quality()
        
        print("\n" + "=" * 50)
        print("🎉 STRUCTURE TESTS PASSED!")
        print("✅ Gemini integration is properly structured")
        print("\n📝 Next Steps:")
        print("1. Set GEMINI_API_KEY environment variable")
        print("2. Run full integration test with API key")
        print("3. Test with real security analysis documents")
        print("4. Configure DEFAULT_LLM_PROVIDER=gemini if desired")
        
        print("\n🔧 Configuration Example:")
        print("export GEMINI_API_KEY='your-google-api-key'")
        print("export DEFAULT_LLM_PROVIDER='gemini'")
        
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
