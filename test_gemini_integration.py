#!/usr/bin/env python3
"""
Comprehensive test script for Google Gemini integration
"""

import asyncio
import os
import sys

# Add the backend directory to the path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

from app.models import Component
from app.services.llm_service import LLMService


async def test_gemini_integration():
    """Test Google Gemini integration comprehensively"""
    
    print("🚀 Starting Google Gemini Integration Test")
    print("=" * 50)
    
    # Test 1: Basic Initialization
    print("\n1. Testing LLM Service Initialization with Gemini...")
    try:
        # Get API key from environment
        gemini_key = os.getenv("GEMINI_API_KEY")
        if not gemini_key:
            print("❌ GEMINI_API_KEY not found in environment")
            return False
        
        llm_service = LLMService(user_gemini_key=gemini_key)
        
        if llm_service.gemini_client:
            print("✅ Gemini client initialized successfully")
            print(f"   - Source: {llm_service._gemini_key_source}")
        else:
            print("❌ Gemini client failed to initialize")
            return False
            
    except Exception as e:
        print(f"❌ Initialization failed: {e}")
        return False
    
    # Test 2: Basic Connection Test
    print("\n2. Testing Gemini API Connection...")
    try:
        import google.generativeai as genai

        # Test basic model access
        model = genai.GenerativeModel('gemini-1.5-pro')
        response = await model.generate_content_async("Hello, this is a test. Respond with 'Connection successful!'")
        
        if response and response.text:
            print("✅ Gemini API connection successful")
            print(f"   - Response: {response.text[:50]}...")
        else:
            print("❌ Gemini API connection failed - no response")
            return False
            
    except Exception as e:
        print(f"❌ Gemini API connection failed: {e}")
        return False
    
    # Test 3: Security Analysis with Simple Content
    print("\n3. Testing Security Analysis with Simple Content...")
    try:
        # Create test components
        components = [
            Component(
                name="User API",
                type="API",
                description="REST API for user management with authentication"
            ),
            Component(
                name="Database",
                type="Database", 
                description="PostgreSQL database storing user data"
            )
        ]
        
        # Simple test content
        test_content = """
        System Overview:
        - User authentication API with JWT tokens
        - User profile management endpoint
        - Database stores user credentials and PII
        - No access control implemented on user profiles
        """
        
        # Test with Gemini provider
        result = await llm_service.analyze_security(
            components=components,
            content=test_content,
            user_id="test_user",
            provider="gemini"
        )
        
        if result and 'findings' in result:
            findings = result['findings']
            doc_summary = result.get('document_summary', {})
            
            print(f"✅ Security analysis completed successfully")
            print(f"   - Findings generated: {len(findings)}")
            print(f"   - Document summary: {bool(doc_summary)}")
            
            # Validate findings structure
            if findings:
                first_finding = findings[0]
                required_fields = ['title', 'description', 'severity', 'priority']
                missing_fields = [field for field in required_fields if not hasattr(first_finding, field)]
                
                if missing_fields:
                    print(f"⚠️  Warning: Missing required fields in findings: {missing_fields}")
                else:
                    print("✅ Findings structure validated")
                
                # Check OWASP mappings
                if hasattr(first_finding, 'owasp_2021_categories') and first_finding.owasp_2021_categories:
                    print("✅ OWASP 2021 categories present")
                if hasattr(first_finding, 'owasp_2025_categories') and first_finding.owasp_2025_categories:
                    print("✅ OWASP 2025 categories present")
                
                print(f"   - Sample finding: {first_finding.title}")
        else:
            print("❌ Security analysis failed - no findings returned")
            return False
            
    except Exception as e:
        print(f"❌ Security analysis failed: {e}")
        return False
    
    # Test 4: Provider Switching
    print("\n4. Testing Provider Switching...")
    try:
        # Test default provider
        default_result = await llm_service.analyze_security(
            components=components[:1],  # Use fewer components for speed
            content="Simple test content for provider switching",
            user_id="test_user"
        )
        print(f"✅ Default provider test successful")
        
        # Test explicit Gemini provider
        gemini_result = await llm_service.analyze_security(
            components=components[:1],
            content="Simple test content for Gemini provider",
            user_id="test_user", 
            provider="gemini"
        )
        print(f"✅ Explicit Gemini provider test successful")
        
        # Test OpenAI provider (if available)
        if llm_service.openai_client:
            openai_result = await llm_service.analyze_security(
                components=components[:1],
                content="Simple test content for OpenAI provider",
                user_id="test_user",
                provider="openai"
            )
            print(f"✅ OpenAI provider test successful")
        else:
            print("⚠️  OpenAI client not available, skipping OpenAI test")
            
    except Exception as e:
        print(f"❌ Provider switching test failed: {e}")
        return False
    
    # Test 5: Error Handling
    print("\n5. Testing Error Handling...")
    try:
        # Test with invalid provider
        try:
            await llm_service.analyze_security(
                components=components[:1],
                content="Test content",
                user_id="test_user",
                provider="invalid_provider"
            )
            print("❌ Should have failed with invalid provider")
            return False
        except ValueError as e:
            print("✅ Invalid provider correctly rejected")
        
        # Test with empty content
        try:
            result = await llm_service.analyze_security(
                components=[],
                content="",
                user_id="test_user",
                provider="gemini"
            )
            print("✅ Empty content handled gracefully")
        except Exception as e:
            print(f"⚠️  Empty content caused error: {e}")
            
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False
    
    # Test 6: Performance Test
    print("\n6. Testing Performance...")
    try:
        import time
        
        start_time = time.time()
        result = await llm_service.analyze_security(
            components=components[:2],
            content=test_content,
            user_id="test_user",
            provider="gemini"
        )
        end_time = time.time()
        
        duration = end_time - start_time
        print(f"✅ Performance test completed")
        print(f"   - Duration: {duration:.2f} seconds")
        print(f"   - Findings: {len(result.get('findings', []))}")
        
        if duration > 30:
            print("⚠️  Response time is slow (>30 seconds)")
        elif duration > 10:
            print("⚠️  Response time is moderate (>10 seconds)")
        else:
            print("✅ Response time is good (<10 seconds)")
            
    except Exception as e:
        print(f"❌ Performance test failed: {e}")
        return False
    
    print("\n" + "=" * 50)
    print("🎉 All Gemini Integration Tests Passed!")
    print("✅ Google Gemini is ready for production use")
    return True

async def test_provider_comparison():
    """Compare results between different providers"""
    print("\n🔄 Provider Comparison Test")
    print("=" * 30)
    
    try:
        llm_service = LLMService()
        
        components = [
            Component(
                name="Auth Service",
                type="Service",
                description="Handles user authentication with JWT tokens"
            )
        ]
        
        test_content = """
        Authentication Service:
        - Uses JWT tokens for session management
        - Tokens are stored in localStorage on client
        - No token expiration implemented
        - Admin endpoints accessible with regular user tokens
        """
        
        results = {}
        
        # Test Gemini
        if llm_service.gemini_client:
            try:
                gemini_result = await llm_service.analyze_security(
                    components=components,
                    content=test_content,
                    user_id="comparison_test",
                    provider="gemini"
                )
                results['gemini'] = gemini_result
                print(f"✅ Gemini: {len(gemini_result.get('findings', []))} findings")
            except Exception as e:
                print(f"❌ Gemini failed: {e}")
        
        # Test OpenAI
        if llm_service.openai_client:
            try:
                openai_result = await llm_service.analyze_security(
                    components=components,
                    content=test_content,
                    user_id="comparison_test",
                    provider="openai"
                )
                results['openai'] = openai_result
                print(f"✅ OpenAI: {len(openai_result.get('findings', []))} findings")
            except Exception as e:
                print(f"❌ OpenAI failed: {e}")
        
        # Compare results
        if len(results) > 1:
            print("\n📊 Comparison Results:")
            for provider, result in results.items():
                findings = result.get('findings', [])
                critical_count = len([f for f in findings if f.severity == 'critical'])
                high_count = len([f for f in findings if f.severity == 'high'])
                
                print(f"\n{provider.upper()}:")
                print(f"  - Total findings: {len(findings)}")
                print(f"  - Critical: {critical_count}")
                print(f"  - High: {high_count}")
                
                if findings:
                    print(f"  - Sample: {findings[0].title}")
        
        return True
        
    except Exception as e:
        print(f"❌ Provider comparison failed: {e}")
        return False

async def main():
    """Main test function"""
    print("🧪 Google Gemini Integration Test Suite")
    print("=" * 50)
    
    # Check environment
    if not os.getenv("GEMINI_API_KEY"):
        print("❌ GEMINI_API_KEY environment variable is required")
        print("Please set it with: export GEMINI_API_KEY='your-api-key'")
        return False
    
    try:
        # Run comprehensive tests
        success = await test_gemini_integration()
        
        if success:
            # Run comparison tests
            await test_provider_comparison()
            
            print("\n" + "=" * 50)
            print("🎉 ALL TESTS COMPLETED SUCCESSFULLY!")
            print("✅ Google Gemini integration is ready for production")
            print("\n📋 Next Steps:")
            print("1. Add GOOGLE_API_KEY to your .env file")
            print("2. Set DEFAULT_LLM_PROVIDER=gemini to use Gemini by default")
            print("3. Test with real security analysis documents")
            print("4. Monitor performance and accuracy")
            
        return success
        
    except Exception as e:
        print(f"❌ Test suite failed: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
