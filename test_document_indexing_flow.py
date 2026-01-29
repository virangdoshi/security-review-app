#!/usr/bin/env python3
"""
Test the complete document indexing and analysis flow
"""
import requests
import time
import json

API_BASE = "http://localhost:8000"

def test_document_indexing_flow():
    """Test the complete flow: upload -> index -> verify -> analyze"""
    
    print("=" * 80)
    print("TESTING DOCUMENT INDEXING AND ANALYSIS FLOW")
    print("=" * 80)
    
    # Test 1: Upload document
    print("\n1. Testing document upload and indexing...")
    simple_content = """
# Security Test Document

## System Overview
This is a test document with security issues:

### Components
1. **API Server** - Node.js on port 8000
2. **Database** - PostgreSQL on port 5432
3. **Web Frontend** - React on port 3000

### Security Issues
1. **No Authentication** - API endpoints are not protected
2. **SQL Injection** - User input not sanitized
3. **XSS** - Output not escaped
4. **Hardcoded Secrets** - API keys in code
"""
    
    files = {'file': ('security_test.md', simple_content, 'text/markdown')}
    data = {'document_type': 'markdown'}
    
    response = requests.post(f"{API_BASE}/api/documents/upload", files=files, data=data)
    if response.status_code != 200:
        print(f"❌ Upload failed: {response.status_code}")
        return False
    
    document = response.json()
    document_id = document['id']
    print(f"✅ Document uploaded: {document_id}")
    
    # Test 2: Check if auto-analysis started
    if 'auto_analysis' in document and document['auto_analysis'].get('started'):
        analysis_id = document['auto_analysis']['analysis_id']
        print(f"✅ Auto-analysis started: {analysis_id}")
    else:
        print(f"❌ Auto-analysis did not start")
        return False
    
    # Test 3: Monitor analysis progress
    print(f"\n2. Monitoring analysis progress...")
    max_wait = 30
    elapsed = 0
    
    while elapsed < max_wait:
        response = requests.get(f"{API_BASE}/api/analysis/analyze/{analysis_id}")
        if response.status_code != 200:
            print(f"❌ Failed to get analysis: {response.status_code}")
            return False
        
        analysis = response.json()
        status = analysis.get('status', 'unknown')
        findings_count = len(analysis.get('findings', []))
        
        print(f"   [{elapsed}s] Status: {status}, Findings: {findings_count}")
        
        if status == 'completed' and findings_count > 0:
            print(f"\n✅ ANALYSIS COMPLETED SUCCESSFULLY!")
            print(f"   Total findings: {findings_count}")
            print(f"   Confidence score: {analysis.get('confidence_score', 0)}")
            
            # Check if findings are real (not "Analysis Error")
            findings = analysis.get('findings', [])
            real_findings = [f for f in findings if f.get('title') != 'Analysis Error']
            
            if len(real_findings) > 0:
                print(f"   Real security findings: {len(real_findings)}")
                print(f"\n   Sample Findings:")
                for i, finding in enumerate(real_findings[:3], 1):
                    print(f"   {i}. [{finding.get('severity', 'N/A')}] {finding.get('title', 'N/A')}")
                    print(f"      {finding.get('description', 'N/A')[:100]}...")
                return True
            else:
                print(f"   ⚠️  All findings are 'Analysis Error' - document indexing issue")
                return False
        
        elif status == 'failed':
            print(f"\n❌ ANALYSIS FAILED")
            return False
        
        time.sleep(3)
        elapsed += 3
    
    print(f"\n❌ TIMEOUT: Analysis did not complete in {max_wait} seconds")
    return False

def test_url_fetching_flow():
    """Test URL fetching with indexing verification"""
    
    print("\n" + "=" * 80)
    print("TESTING URL FETCHING WITH INDEXING VERIFICATION")
    print("=" * 80)
    
    # Test URL
    test_url = "https://example.com"
    
    print(f"\n1. Fetching document from URL: {test_url}")
    response = requests.post(
        f"{API_BASE}/api/integrations/fetch-document-by-url",
        json={"url": test_url},
        timeout=30
    )
    
    if response.status_code != 200:
        print(f"❌ URL fetch failed: {response.status_code}")
        return False
    
    data = response.json()
    document_id = data['document']['id']
    print(f"✅ URL fetch successful")
    print(f"   Document ID: {document_id}")
    print(f"   Title: {data['document']['title']}")
    print(f"   Indexed: {data['document'].get('indexed', False)}")
    
    # Check auto-analysis
    auto_analysis = data.get('auto_analysis', {})
    if auto_analysis.get('started'):
        analysis_id = auto_analysis.get('analysis_id')
        print(f"✅ Auto-analysis started: {analysis_id}")
        
        # Monitor analysis
        print(f"\n2. Monitoring analysis progress...")
        max_wait = 30
        elapsed = 0
        
        while elapsed < max_wait:
            response = requests.get(f"{API_BASE}/api/analysis/analyze/{analysis_id}")
            if response.status_code != 200:
                print(f"❌ Failed to get analysis: {response.status_code}")
                return False
            
            analysis = response.json()
            status = analysis.get('status', 'unknown')
            findings_count = len(analysis.get('findings', []))
            
            print(f"   [{elapsed}s] Status: {status}, Findings: {findings_count}")
            
            if status == 'completed' and findings_count > 0:
                print(f"\n✅ URL-based analysis completed!")
                print(f"   Total findings: {findings_count}")
                
                # Check for real findings
                findings = analysis.get('findings', [])
                real_findings = [f for f in findings if f.get('title') != 'Analysis Error']
                
                if len(real_findings) > 0:
                    print(f"   Real security findings: {len(real_findings)}")
                    return True
                else:
                    print(f"   ⚠️  All findings are 'Analysis Error'")
                    return False
            
            elif status == 'failed':
                print(f"\n❌ Analysis failed")
                return False
            
            time.sleep(3)
            elapsed += 3
        
        print(f"\n❌ TIMEOUT: URL analysis did not complete")
        return False
    else:
        print(f"❌ Auto-analysis did not start")
        return False

if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("DOCUMENT INDEXING AND ANALYSIS FLOW TEST")
    print("=" * 80)
    
    # Test document upload flow
    upload_success = test_document_indexing_flow()
    
    # Test URL fetching flow
    url_success = test_url_fetching_flow()
    
    print("\n" + "=" * 80)
    if upload_success and url_success:
        print("✅ ALL TESTS PASSED")
        print("   - Document indexing works")
        print("   - Document verification works")
        print("   - Analysis starts after indexing")
        print("   - Real security findings generated")
    else:
        print("❌ SOME TESTS FAILED")
        print("   - Check logs for indexing issues")
    
    print("=" * 80)
