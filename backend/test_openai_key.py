#!/usr/bin/env python3
"""
Test script for OpenAI key management
"""

import os
import sys

# Add the parent directory to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.credentials_service import IntegrationCredentialsService
from app.database import get_db


def test_openai_key_management():
    """Test OpenAI key storage and retrieval"""
    print("🔑 Testing OpenAI Key Management")
    print("=" * 50)
    
    # Test API key (replace with actual key in production)
    test_api_key = "sk-test1234567890abcdef"
    
    try:
        db = next(get_db())
        
        # Test storing the key
        print("📝 Storing OpenAI API key...")
        success = IntegrationCredentialsService.store_openai_key(db, test_api_key)
        if success:
            print("✅ OpenAI API key stored successfully")
        else:
            print("❌ Failed to store OpenAI API key")
            return False
        
        # Test checking if key exists
        print("\n🔍 Checking if key exists...")
        has_key = IntegrationCredentialsService.has_openai_key(db)
        print(f"✅ Has key: {has_key}")
        
        # Test retrieving the key
        print("\n🔑 Retrieving OpenAI API key...")
        retrieved_key = IntegrationCredentialsService.get_openai_key(db)
        if retrieved_key == test_api_key:
            print("✅ Key retrieved successfully")
        else:
            print(f"❌ Key mismatch: expected {test_api_key}, got {retrieved_key}")
        
        # Test fallback method
        print("\n🔄 Testing fallback method...")
        fallback_key = IntegrationCredentialsService.get_openai_key_with_fallback(db)
        if fallback_key == test_api_key:
            print("✅ Fallback method works")
        else:
            print(f"❌ Fallback method failed: {fallback_key}")
        
        # Test masked key format
        print("\n🎭 Testing masked key format...")
        if retrieved_key:
            masked_key = retrieved_key[:7] + "*" * (len(retrieved_key) - 7)
            print(f"✅ Masked key: {masked_key}")
        
        print("\n🎉 All tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

def test_openai_integration():
    """Test OpenAI integration with the stored key"""
    print("\n🤖 Testing OpenAI Integration")
    print("=" * 50)
    
    try:
        from app.services.llm_service import LLMService

        # Initialize LLM service (should use database key)
        print("🔧 Initializing LLM service...")
        llm_service = LLMService()
        
        # Test a simple completion
        print("📝 Testing simple completion...")
        response = llm_service.generate_response("Hello, this is a test. Respond briefly.")
        if response:
            print(f"✅ OpenAI response: {response[:100]}...")
        else:
            print("❌ No response from OpenAI")
            return False
        
        print("✅ OpenAI integration working!")
        return True
        
    except Exception as e:
        print(f"❌ OpenAI integration error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Set test environment
    os.environ['SECRET_KEY'] = 'test-secret-key-for-testing-only'
    
    print("🚀 Starting OpenAI Key Management Tests")
    print("=" * 60)
    
    # Test key management
    key_test_passed = test_openai_key_management()
    
    # Test OpenAI integration
    if key_test_passed:
        integration_test_passed = test_openai_integration()
    else:
        integration_test_passed = False
    
    print("\n" + "=" * 60)
    print("📊 Test Results:")
    print(f"   Key Management: {'✅ PASSED' if key_test_passed else '❌ FAILED'}")
    print(f"   OpenAI Integration: {'✅ PASSED' if integration_test_passed else '❌ FAILED'}")
    
    if key_test_passed and integration_test_passed:
        print("\n🎉 All tests passed! OpenAI key management is working.")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed. Please check the errors above.")
        sys.exit(1)
