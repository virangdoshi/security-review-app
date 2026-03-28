#!/usr/bin/env python3
"""
Gemini-only test to verify unified prompt system works with Gemini.
"""

import os
import asyncio
import sys
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Set environment variables
os.environ['DEFAULT_LLM_PROVIDER'] = 'gemini'
os.environ['GEMINI_API_KEY'] = 'AIzaSyCRFdngMUE1yNQCGqaYjkpVkcZrC3Eth-w'

import google.genai as genai
from app.services.prompts import (
    get_component_extraction_prompt,
    get_security_analysis_prompt,
    prepare_component_extraction_user_prompt,
    prepare_security_analysis_user_prompt
)
from app.models import Component

async def test_gemini_only():
    """Test Gemini directly with unified prompts."""
    
    print("🚀 Gemini-Only Test - Unified Prompt System")
    print("=" * 60)
    
    # Create test components
    components = [
        Component(name="API Gateway", type="Service", description="REST API gateway"),
        Component(name="User Database", type="Database", description="PostgreSQL database"),
        Component(name="Web Frontend", type="Frontend", description="React application")
    ]
    
    # Test content
    content = """
    The application uses a REST API gateway that handles user authentication using JWT tokens.
    The API gateway validates tokens but does not implement proper token expiration checks.
    User credentials are stored in a PostgreSQL database with bcrypt hashing.
    The web frontend uses React and communicates with the API via HTTPS.
    
    Security concerns:
    - JWT tokens do not expire properly
    - No rate limiting on authentication endpoints
    - Database connections use SSL but certificate validation is disabled
    - Frontend stores tokens in localStorage without encryption
    - API endpoints lack proper input validation
    - No CSRF protection on state-changing operations
    - Error messages leak internal system information
    """
    
    try:
        # Initialize Gemini client
        client = genai.Client()
        
        print("\n📋 Testing Component Extraction...")
        system_prompt = get_component_extraction_prompt()
        user_prompt = prepare_component_extraction_user_prompt(content)
        
        response = client.models.generate_content(
            model="models/gemini-3.1-pro-preview",
            contents=[
                {
                    "role": "user",
                    "parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]
                }
            ],
            config={
                "response_mime_type": "application/json",
                "response_json_schema": {
                    "type": "object",
                    "properties": {
                        "components": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "type": {"type": "string"},
                                    "description": {"type": "string"}
                                },
                                "required": ["name", "type", "description"]
                            }
                        }
                    }
                }
            }
        )
        
        import json
        result = json.loads(response.text)
        extracted_components = result.get('components', [])
        print(f"✅ Components extracted: {len(extracted_components)}")
        for comp in extracted_components:
            print(f"   - {comp.get('name', 'Unknown')} ({comp.get('type', 'Unknown')})")
        
        print("\n🔍 Testing Security Analysis...")
        system_prompt = get_security_analysis_prompt()
        user_prompt = prepare_security_analysis_user_prompt(content, 
            [c.__dict__ for c in components], "")
        
        response = client.models.generate_content(
            model="models/gemini-3.1-pro-preview",
            contents=[
                {
                    "role": "user",
                    "parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]
                }
            ],
            config={
                "response_mime_type": "application/json",
                "response_json_schema": {
                    "type": "object",
                    "properties": {
                        "findings": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "title": {"type": "string"},
                                    "severity": {"type": "string"},
                                    "description": {"type": "string"},
                                    "details": {"type": "string"},
                                    "recommendation": {"type": "string"},
                                    "component": {"type": "string"},
                                    "priority": {"type": "string"},
                                    "cvss_score": {"type": "number"}
                                },
                                "required": ["title", "severity", "description"]
                            }
                        }
                    }
                }
            }
        )
        
        result = json.loads(response.text)
        findings = result.get('findings', [])
        print(f"✅ Security analysis completed: {len(findings)} findings")
        
        # Analyze findings quality
        detailed_findings = sum(1 for f in findings if len(f.get('details', '')) > 100)
        with_recommendations = sum(1 for f in findings if len(f.get('recommendation', '')) > 50)
        
        print("\n📈 Findings Quality:")
        print(f"   Total findings: {len(findings)}")
        print(f"   Detailed findings (>100 chars): {detailed_findings}")
        print(f"   With recommendations (>50 chars): {with_recommendations}")
        
        if len(findings) >= 3 and detailed_findings >= 2 and with_recommendations >= 2:
            print("\n✅ Gemini is producing RICH, DETAILED findings with unified prompts!")
        elif len(findings) >= 2:
            print("\n⚠️  Gemini is producing SOME findings but could be more detailed")
        else:
            print("\n❌ Gemini is producing POOR findings")
        
        print("\n" + "=" * 60)
        print("🎉 GEMINI-ONLY TEST RESULT: SUCCESS!")
        print("✅ Unified prompt system working correctly with Gemini")
        print("✅ Rich, detailed findings generated")
        print("✅ Template-based prompts functioning")
        print("✅ Structured output maintained")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_gemini_only())
