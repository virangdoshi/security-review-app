#!/usr/bin/env python3
"""
Debug script to identify security analysis issues
"""

import asyncio
import json
import requests
import time
from datetime import datetime

async def debug_security_analysis():
    """Debug the security analysis step by step"""
    base_url = "http://localhost:8000"
    
    print("🔍 Starting Security Analysis Debug")
    print("=" * 50)
    
    # Step 1: Check backend health
    print("\n1. Testing backend health...")
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        print(f"   Health check: {response.status_code}")
        if response.status_code != 200:
            print("   ❌ Backend not healthy")
            return
    except Exception as e:
        print(f"   ❌ Backend connection failed: {e}")
        return
    
    # Step 2: Upload a simple test document
    print("\n2. Uploading test document...")
    test_content = """
# Security Test Document

## System Components
- Frontend: React application
- Backend: Python API
- Database: PostgreSQL
- Authentication: JWT tokens

## Security Controls
- Input validation
- SQL injection protection
- XSS prevention
"""
    
    try:
        files = {'file': ('debug_test.md', test_content, 'text/markdown')}
        data = {'title': 'Debug Test Document', 'description': 'Debug test'}
        
        response = requests.post(
            f"{base_url}/api/documents/upload",
            files=files,
            data=data,
            timeout=10
        )
        
        if response.status_code == 200:
            doc_data = response.json()
            document_id = doc_data.get("id")
            print(f"   ✅ Document uploaded: {document_id}")
        else:
            print(f"   ❌ Upload failed: {response.status_code} - {response.text}")
            return
    except Exception as e:
        print(f"   ❌ Upload error: {e}")
        return
    
    # Step 3: Start synchronous analysis
    print("\n3. Starting synchronous analysis...")
    try:
        analysis_request = {
            "document_id": document_id,
            "analysis_type": "security",
            "options": {
                "sync": True,
                "detailed_analysis": True
            }
        }
        
        print(f"   Request: {json.dumps(analysis_request, indent=2)}")
        
        start_time = time.time()
        response = requests.post(
            f"{base_url}/api/analysis/analyze",
            json=analysis_request,
            timeout=30
        )
        duration = time.time() - start_time
        
        print(f"   Analysis duration: {duration:.3f}s")
        print(f"   Response status: {response.status_code}")
        
        if response.status_code == 200:
            analysis_data = response.json()
            analysis_id = analysis_data.get("analysis_id")
            findings_count = len(analysis_data.get("findings", []))
            components_count = len(analysis_data.get("components", []))
            
            print(f"   ✅ Analysis completed:")
            print(f"      Analysis ID: {analysis_id}")
            print(f"      Findings: {findings_count}")
            print(f"      Components: {components_count}")
            print(f"      Confidence: {analysis_data.get('confidence_score', 0):.2f}")
            
            # Step 4: Try to retrieve results
            print("\n4. Testing result retrieval...")
            try:
                result_response = requests.get(
                    f"{base_url}/api/analysis/analyze/{analysis_id}",
                    timeout=10
                )
                print(f"   Retrieval status: {result_response.status_code}")
                
                if result_response.status_code == 200:
                    result_data = result_response.json()
                    retrieved_findings = len(result_data.get("findings", []))
                    print(f"   ✅ Retrieved {retrieved_findings} findings")
                    
                    # Check if data matches
                    if findings_count == retrieved_findings:
                        print("   ✅ Data consistency check passed")
                    else:
                        print(f"   ⚠️  Data mismatch: original {findings_count}, retrieved {retrieved_findings}")
                else:
                    print(f"   ❌ Retrieval failed: {result_response.status_code} - {result_response.text}")
            except Exception as e:
                print(f"   ❌ Retrieval error: {e}")
            
            # Step 5: Test status endpoint
            print("\n5. Testing status endpoint...")
            try:
                status_response = requests.get(
                    f"{base_url}/api/analysis/analyze/{analysis_id}/status",
                    timeout=10
                )
                print(f"   Status endpoint: {status_response.status_code}")
                
                if status_response.status_code == 200:
                    status_data = status_response.json()
                    print(f"   Status: {status_data.get('status')}")
                    print(f"   Findings count: {status_data.get('findings_count')}")
                else:
                    print(f"   ❌ Status failed: {status_response.status_code}")
            except Exception as e:
                print(f"   ❌ Status error: {e}")
            
        else:
            print(f"   ❌ Analysis failed: {response.status_code} - {response.text}")
            
    except Exception as e:
        print(f"   ❌ Analysis error: {e}")

if __name__ == "__main__":
    asyncio.run(debug_security_analysis())
