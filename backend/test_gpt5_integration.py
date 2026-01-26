#!/usr/bin/env python3
"""
Test the complete gpt-5-mini integration
"""

import asyncio

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

async def test_gpt5_mini_integration():
    """Test the complete gpt-5-mini integration"""
    
    # Import the LLM service
    import sys
    sys.path.append('/home/virang/Documents/Github/new-proj/backend')
    
    from app.services.llm_service import LLMService
    
    print("🧪 Testing GPT-5-Mini Integration...")
    
    # Initialize the LLM service
    llm_service = LLMService()
    
    print(f"📊 Service Status:")
    print(f"  - GPT-5-mini configured: {bool(llm_service.gpt5_mini_service)}")
    print(f"  - Default provider: {llm_service.default_provider}")
    
    if not llm_service.gpt5_mini_service:
        print("❌ GPT-5-mini service not available")
        return
    
    # Test component extraction
    print("\n🔧 Testing component extraction...")
    test_content = """
    The application consists of:
    - Web frontend built with React
    - Node.js backend API
    - PostgreSQL database
    - Redis cache
    - Authentication service using JWT
    """
    
    try:
        components = await llm_service.extract_components(test_content, provider="gpt-5-mini")
        print(f"✅ Extracted {len(components)} components:")
        for comp in components:
            print(f"  - {comp.name} ({comp.type})")
    except Exception as e:
        print(f"❌ Component extraction failed: {e}")
    
    # Test security analysis
    print("\n🛡️ Testing security analysis...")
    try:
        analysis = await llm_service.analyze_security(components, test_content, provider="gpt-5-mini")
        findings = analysis.get("findings", [])
        threats = analysis.get("threats", [])
        print(f"✅ Analysis complete:")
        print(f"  - Findings: {len(findings)}")
        print(f"  - Threats: {len(threats)}")
        if findings:
            print(f"  - Sample finding: {findings[0].get('title', 'N/A')}")
    except Exception as e:
        print(f"❌ Security analysis failed: {e}")
    
    # Test threat analysis
    print("\n🎯 Testing threat analysis...")
    try:
        threats = await llm_service.analyze_threats(components, test_content, provider="gpt-5-mini")
        print(f"✅ Generated {len(threats)} threats")
        if threats:
            print(f"  - Sample threat: {threats[0].title if hasattr(threats[0], 'title') else 'N/A'}")
    except Exception as e:
        print(f"❌ Threat analysis failed: {e}")
    
    print("\n🎉 GPT-5-Mini integration test complete!")

if __name__ == "__main__":
    asyncio.run(test_gpt5_mini_integration())
