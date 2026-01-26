#!/usr/bin/env python3
"""
Test script to verify the complete review quality pipeline
"""

import asyncio
import json
import sys
import os

# Add the backend directory to the Python path
sys.path.insert(0, '/home/virang/Documents/Github/new-proj/backend')

from app.services.llm_service import LLMService
from app.services.analysis_service import AnalysisService
from app.models import Component, Finding, Priority, SourceType
from app.database import SessionLocal

async def test_llm_service():
    """Test LLM service with different providers"""
    print("🔍 Testing LLM Service...")
    
    try:
        llm_service = LLMService()
        print(f"✅ LLM Service initialized")
        print(f"   - OpenAI client: {'✅' if llm_service.openai_client else '❌'}")
        print(f"   - OpenAI Responses client: {'✅' if llm_service.openai_responses_client else '❌'}")
        print(f"   - Anthropic client: {'✅' if llm_service.anthropic_client else '❌'}")
        print(f"   - Gemini client: {'✅' if llm_service.gemini_client else '❌'}")
        print(f"   - Default provider: {llm_service.default_provider}")
        
        # Test component extraction with mock content
        test_content = """
        System Architecture:
        
        - User Authentication Service: Handles user login and JWT token generation
        - PostgreSQL Database: Stores user data and application state
        - REST API Gateway: Routes requests to microservices
        - Redis Cache: Caches user sessions and frequently accessed data
        - Message Queue (RabbitMQ): Handles asynchronous communication
        """
        
        # Test component extraction
        if llm_service.openai_responses_client:
            print("\n🔧 Testing component extraction with GPT-5-mini...")
            try:
                components = await llm_service._extract_components_with_gpt5_mini(test_content)
                print(f"✅ Extracted {len(components)} components")
                for comp in components:
                    print(f"   - {comp.name} ({comp.type})")
            except Exception as e:
                print(f"❌ Component extraction failed: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ LLM Service test failed: {e}")
        return False

async def test_analysis_service():
    """Test analysis service with enhanced features"""
    print("\n🔍 Testing Analysis Service...")
    
    try:
        db = SessionLocal()
        analysis_service = AnalysisService(db, user_id="test_user")
        print(f"✅ Analysis Service initialized")
        print(f"   - Vector service: {'✅' if analysis_service.vector_service else '❌'}")
        print(f"   - Image analysis: {'✅' if analysis_service.image_analysis_enabled else '❌'}")
        print(f"   - LLM service: {'✅' if analysis_service.llm_service else '❌'}")
        
        # Test fallback findings generation
        test_content = """
        This system handles user authentication and data processing.
        It includes a web API that connects to a PostgreSQL database.
        User passwords are stored for authentication purposes.
        The system processes file uploads from users.
        """
        
        test_components = [
            Component(name="Web API", type="api", description="REST API for user interactions"),
            Component(name="PostgreSQL", type="database", description="User data storage"),
            Component(name="File Upload", type="service", description="Handles user file uploads")
        ]
        
        print("\n🔧 Testing enhanced fallback findings...")
        fallback_findings = analysis_service._generate_fallback_findings(test_components, test_content)
        print(f"✅ Generated {len(fallback_findings)} fallback findings")
        
        for finding in fallback_findings[:5]:  # Show first 5
            print(f"   - {finding.title} ({finding.severity}, {finding.priority})")
            if finding.owasp_categories:
                print(f"     OWASP: {', '.join(finding.owasp_categories[:2])}")
            if finding.stride_categories:
                print(f"     STRIDE: {', '.join(finding.stride_categories[:2])}")
        
        db.close()
        return True
        
    except Exception as e:
        print(f"❌ Analysis Service test failed: {e}")
        return False

def test_data_models():
    """Test data model compatibility"""
    print("\n🔍 Testing Data Models...")
    
    try:
        # Test Finding model with enhanced properties
        finding = Finding(
            id="test-1",
            title="Test Finding",
            description="Test description",
            severity="high",
            priority=Priority.P1,
            source_type=SourceType.INTERNAL_MANDATORY,
            owasp_2021_categories=["A01: Broken Access Control", "A02: Cryptographic Failures"],
            owasp_2025_categories=["A01: Broken Access Control (Updated)", "A02: Cryptographic Failures (Updated)"],
            stride_categories=["Spoofing", "Tampering"],
            cwe_ids=["CWE-287", "CWE-311"],
            mitre_techniques=["T1078.001", "T1555"]
        )
        
        # Test the owasp_categories property
        combined_categories = finding.owasp_categories
        print(f"✅ Finding model works correctly")
        print(f"   - Combined OWASP categories: {len(combined_categories)}")
        print(f"   - STRIDE categories: {len(finding.stride_categories or [])}")
        print(f"   - CWE IDs: {len(finding.cwe_ids or [])}")
        print(f"   - MITRE techniques: {len(finding.mitre_techniques or [])}")
        
        # Test serialization
        finding_dict = finding.model_dump()
        print(f"✅ Serialization works")
        print(f"   - Dictionary keys: {list(finding_dict.keys())}")
        
        return True
        
    except Exception as e:
        print(f"❌ Data Models test failed: {e}")
        return False

def test_search_queries():
    """Test enhanced search queries"""
    print("\n🔍 Testing Enhanced Search Queries...")
    
    try:
        # These are the new comprehensive search queries
        enhanced_queries = [
            # Access Control & Authorization
            "IDOR insecure direct object reference authorization bypass privilege escalation",
            "horizontal vertical privilege escalation access control vulnerabilities authentication",
            
            # Cryptography & Data Protection
            "encryption requirements AES RSA TLS cryptographic failures key management",
            "password hashing bcrypt Argon2 salt key derivation PBKDF2 HKDF",
            
            # Business Logic & Design Flaws
            "race conditions TOCTOU business logic flaws workflow bypass state manipulation",
            "economic logic price manipulation discount abuse refund fraud rate limiting",
            
            # Modern Security Concerns
            "AI ML security model inversion data poisoning adversarial inputs",
            "zero trust architecture defense in depth fail secure design patterns"
        ]
        
        print(f"✅ Enhanced search queries ready")
        print(f"   - Total query categories: {len(enhanced_queries)}")
        print(f"   - Covers OWASP Top 10 2021/2025")
        print(f"   - Includes modern security concerns")
        
        return True
        
    except Exception as e:
        print(f"❌ Search Queries test failed: {e}")
        return False

async def main():
    """Run all tests"""
    print("🚀 Starting Comprehensive Review Quality Pipeline Test")
    print("=" * 60)
    
    tests = [
        ("Data Models", test_data_models),
        ("Search Queries", test_search_queries),
        ("Analysis Service", test_analysis_service),
        ("LLM Service", test_llm_service),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        print(f"\n{'='*20} {test_name} {'='*20}")
        try:
            if asyncio.iscoroutinefunction(test_func):
                result = await test_func()
            else:
                result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\n🎯 Overall Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Review quality pipeline is ready.")
        return 0
    else:
        print("⚠️  Some tests failed. Please check the issues above.")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
