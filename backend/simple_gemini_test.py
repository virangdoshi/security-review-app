#!/usr/bin/env python3
"""
Simple test to verify Gemini security analysis produces rich findings.
"""

import os
import asyncio
import sys
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Set environment variables before importing
os.environ['DEFAULT_LLM_PROVIDER'] = 'gemini'
os.environ['GEMINI_API_KEY'] = 'AIzaSyCRFdngMUE1yNQCGqaYjkpVkcZrC3Eth-w'

from app.services.llm_service import LLMService
from app.models import Component

async def test_gemini_directly():
    """Test Gemini directly without LLMService wrapper."""
    
    try:
        import google.genai as genai
        client = genai.Client()
        
        # Create test components
        components = [
            Component(
                name="API Gateway",
                type="Service",
                description="REST API gateway handling authentication and routing"
            ),
            Component(
                name="User Database", 
                type="Database",
                description="PostgreSQL database storing user credentials and profiles"
            ),
            Component(
                name="Web Frontend",
                type="Frontend",
                description="React application with user authentication"
            )
        ]
        
        # Test content with security issues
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
        
        print("🔍 Testing Gemini directly...")
        
        # Use the new centralized prompts
        from app.services.prompts import get_security_analysis_prompt, prepare_security_analysis_user_prompt
        
        system_prompt = get_security_analysis_prompt()
        user_prompt = prepare_security_analysis_user_prompt(content, 
            [c.__dict__ for c in components], "")
        
        print(f"System prompt length: {len(system_prompt)}")
        print(f"User prompt length: {len(user_prompt)}")
        
        # Call Gemini directly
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
                                    "evidence": {"type": "string"},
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
        
        # Parse and analyze results
        import json
        result = json.loads(response.text)
        findings = result.get('findings', [])
        
        print(f"\n📊 Analysis Results:")
        print(f"Total findings: {len(findings)}")
        
        # Analyze findings richness
        if findings:
            print("\n🔍 Detailed Findings Analysis:")
            for i, finding in enumerate(findings[:5]):  # Show first 5 findings
                print(f"\n{i+1}. {finding.get('title', 'Unknown')}")
                print(f"   Severity: {finding.get('severity', 'Unknown')}")
                print(f"   Description: {finding.get('description', 'No description')[:100]}...")
                
                # Check for rich details
                details = finding.get('details', '')
                if details and len(details) > 50:
                    print(f"   Details: {details[:100]}...")
                    print("   ✅ Rich details present")
                else:
                    print("   ⚠️  Limited details")
                
                # Check for recommendations
                rec = finding.get('recommendation', '')
                if rec and len(rec) > 30:
                    print(f"   Recommendation: {rec[:100]}...")
                    print("   ✅ Detailed recommendation")
                else:
                    print("   ⚠️  Basic recommendation")
                
                # Check for evidence
                evidence = finding.get('evidence', '')
                if evidence:
                    print(f"   Evidence: {evidence[:80]}...")
                    print("   ✅ Evidence provided")
                else:
                    print("   ⚠️  No evidence")
        else:
            print("❌ No findings generated")
            
        # Check overall richness
        total_findings = len(findings)
        detailed_findings = sum(1 for f in findings if len(f.get('details', '')) > 100)
        with_recommendations = sum(1 for f in findings if len(f.get('recommendation', '')) > 50)
        with_evidence = sum(1 for f in findings if f.get('evidence', ''))
        
        print(f"\n📈 Richness Metrics:")
        print(f"   Total findings: {total_findings}")
        print(f"   Detailed findings (>100 chars): {detailed_findings}")
        print(f"   With recommendations (>50 chars): {with_recommendations}")
        print(f"   With evidence: {with_evidence}")
        
        # Determine if analysis is rich
        if total_findings >= 3 and detailed_findings >= 2 and with_recommendations >= 2:
            print("\n✅ Gemini security analysis is producing RICH, DETAILED findings!")
        elif total_findings >= 2:
            print("\n⚠️  Gemini security analysis is producing SOME findings but needs more detail")
        else:
            print("\n❌ Gemini security analysis is producing POOR findings")
            
    except Exception as e:
        print(f"❌ Error during analysis: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_gemini_directly())
