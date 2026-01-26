#!/usr/bin/env python3

import asyncio
import sys
import os

# Add the backend directory to the path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

from app.services.llm_service import LLMService

async def test_llm_quality():
    """Test that the LLM service is using the upgraded models"""
    
    print("🔍 Testing LLM Quality Fix")
    print("=========================")
    print()
    
    # Initialize LLM service
    llm_service = LLMService()
    
    print(f"Default provider: {llm_service.default_provider}")
    print(f"OpenAI client configured: {bool(llm_service.openai_client)}")
    print(f"GPT-5-mini client configured: {bool(llm_service.openai_responses_client)}")
    print()
    
    # Test component extraction (should use gpt-4o-mini - this is fine for simple tasks)
    print("📋 Testing component extraction...")
    try:
        test_content = "The system has a web frontend, REST API backend, and PostgreSQL database."
        components = await llm_service.extract_components(test_content, user_id="test")
        print(f"✅ Component extraction successful: {len(components)} components found")
        for comp in components:
            print(f"   - {comp.name} ({comp.type})")
    except Exception as e:
        print(f"❌ Component extraction failed: {e}")
    
    print()
    
    # Test security analysis (should use gpt-4o now)
    print("🔒 Testing security analysis...")
    try:
        from app.models import Component
        
        test_components = [
            Component(name="Web Frontend", type="Frontend", description="React web application"),
            Component(name="API Gateway", type="API", description="REST API gateway"),
            Component(name="Database", type="Database", description="PostgreSQL database")
        ]
        
        test_security_content = """
        System Architecture:
        - Web frontend communicates with API gateway
        - API gateway handles authentication and routes to services
        - Database stores user data with basic encryption
        - No rate limiting implemented
        - Admin panel accessible without proper authorization
        """
        
        result = await llm_service.analyze_security(
            components=test_components,
            content=test_security_content,
            user_id="test"
        )
        
        findings = result.get('findings', [])
        print(f"✅ Security analysis successful: {len(findings)} findings generated")
        
        # Check for quality indicators
        detailed_findings = 0
        for finding in findings[:3]:  # Check first 3 findings
            if hasattr(finding, 'description') and len(finding.description) > 100:
                detailed_findings += 1
                print(f"   - {finding.title}: {finding.description[:100]}...")
        
        if detailed_findings >= 2:
            print("✅ Quality appears good - findings are detailed")
        else:
            print("⚠️  Quality may be low - findings lack detail")
            
    except Exception as e:
        print(f"❌ Security analysis failed: {e}")
    
    print()
    print("🎯 Quality fix test completed")

if __name__ == "__main__":
    asyncio.run(test_llm_quality())
