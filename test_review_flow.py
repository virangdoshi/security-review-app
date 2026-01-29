#!/usr/bin/env python3
"""
Comprehensive test script for the review feature end-to-end flow:
1. Fetch URL and create document
2. Index document in Pinecone
3. Start security analysis automatically
4. Monitor analysis completion
5. Verify security findings are generated
"""

import requests
import time
import json
import sys

API_BASE = "http://localhost:8000"

def test_url_fetch_and_review():
    """Test the complete URL fetch -> index -> analyze -> complete flow"""
    
    print("=" * 80)
    print("TESTING REVIEW FEATURE END-TO-END")
    print("=" * 80)
    
    # Test URL - using a public Confluence page
    test_url = "https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/33259521/Design+Doc+Microservices+Architecture+Migration"
    
    print(f"\n1. Fetching document from URL: {test_url}")
    print("-" * 80)
    
    try:
        response = requests.post(
            f"{API_BASE}/api/integrations/fetch-document-by-url",
            json={"url": test_url},
            timeout=60
        )
        
        if response.status_code != 200:
            print(f"❌ FAILED: URL fetch returned {response.status_code}")
            print(f"Response: {response.text}")
            return False
        
        data = response.json()
        print(f"✅ URL fetch successful")
        print(f"   Document ID: {data['document']['id']}")
        print(f"   Title: {data['document']['title']}")
        print(f"   Indexed: {data['document'].get('indexed', False)}")
        
        document_id = data['document']['id']
        auto_analysis = data.get('auto_analysis', {})
        
        if auto_analysis.get('started'):
            print(f"✅ Auto-analysis started")
            print(f"   Analysis ID: {auto_analysis.get('analysis_id')}")
            analysis_id = auto_analysis.get('analysis_id')
        else:
            print(f"❌ Auto-analysis did NOT start")
            print(f"   Error: {auto_analysis.get('error', 'Unknown')}")
            print(f"   Message: {auto_analysis.get('message', 'Unknown')}")
            return False
        
    except Exception as e:
        print(f"❌ FAILED: URL fetch error: {e}")
        return False
    
    print(f"\n2. Verifying document is indexed")
    print("-" * 80)
    
    try:
        response = requests.get(f"{API_BASE}/api/documents/{document_id}")
        if response.status_code == 200:
            doc_data = response.json()
            print(f"✅ Document found in database")
            print(f"   Filename: {doc_data.get('filename')}")
            print(f"   Type: {doc_data.get('document_type')}")
            print(f"   Status: {doc_data.get('status')}")
        else:
            print(f"⚠️  Document not found in SQL (status {response.status_code})")
            print(f"   This is OK if using Pinecone-only storage")
    except Exception as e:
        print(f"⚠️  Could not verify document: {e}")
    
    print(f"\n3. Monitoring analysis progress")
    print("-" * 80)
    
    max_wait = 120  # 2 minutes
    poll_interval = 3  # 3 seconds
    elapsed = 0
    
    while elapsed < max_wait:
        try:
            response = requests.get(f"{API_BASE}/api/analysis/analyze/{analysis_id}")
            if response.status_code != 200:
                print(f"❌ FAILED: Could not get analysis (status {response.status_code})")
                return False
            
            analysis = response.json()
            status = analysis.get('status', 'unknown')
            findings_count = len(analysis.get('findings', []))
            components_count = len(analysis.get('components', []))
            
            print(f"   [{elapsed}s] Status: {status}, Findings: {findings_count}, Components: {components_count}")
            
            if status == 'completed' and findings_count > 0:
                print(f"\n✅ ANALYSIS COMPLETED SUCCESSFULLY!")
                print(f"   Total findings: {findings_count}")
                print(f"   Components identified: {components_count}")
                print(f"   Confidence score: {analysis.get('confidence_score', 0)}")
                
                # Show sample findings
                print(f"\n   Sample Findings:")
                for i, finding in enumerate(analysis['findings'][:3], 1):
                    print(f"   {i}. [{finding.get('severity', 'N/A')}] {finding.get('title', 'N/A')}")
                
                return True
            
            elif status == 'failed':
                print(f"\n❌ ANALYSIS FAILED")
                if findings_count > 0:
                    print(f"   Error: {analysis['findings'][0].get('description', 'Unknown error')}")
                return False
            
            elif status in ['pending', 'processing']:
                # Still processing, continue waiting
                time.sleep(poll_interval)
                elapsed += poll_interval
            else:
                print(f"\n⚠️  Unknown status: {status}")
                time.sleep(poll_interval)
                elapsed += poll_interval
                
        except Exception as e:
            print(f"❌ Error checking analysis: {e}")
            return False
    
    print(f"\n❌ TIMEOUT: Analysis did not complete in {max_wait} seconds")
    print(f"   Final status: {status}")
    print(f"   This indicates the analysis is stuck or taking too long")
    return False


def check_existing_review(review_id):
    """Check the status of an existing review"""
    print(f"\nChecking existing review: {review_id}")
    print("-" * 80)
    
    try:
        response = requests.get(f"{API_BASE}/api/analysis/analyze/{review_id}")
        if response.status_code != 200:
            print(f"❌ Review not found (status {response.status_code})")
            return
        
        analysis = response.json()
        print(f"Status: {analysis.get('status')}")
        print(f"Document ID: {analysis.get('document_id')}")
        print(f"Document Title: {analysis.get('document_title')}")
        print(f"Findings: {len(analysis.get('findings', []))}")
        print(f"Components: {len(analysis.get('components', []))}")
        print(f"Started: {analysis.get('started_at')}")
        print(f"Completed: {analysis.get('completed_at')}")
        
        if analysis.get('status') == 'processing':
            print(f"\n⚠️  Review is STUCK in processing state")
            print(f"   This needs to be fixed by restarting the analysis")
        
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("REVIEW FEATURE END-TO-END TEST")
    print("=" * 80)
    
    # First check the existing stuck review
    print("\n📋 PART 1: Checking existing stuck review")
    check_existing_review("a28f76a7-429d-403d-b1ee-42f7dbe15897")
    
    # Then run a full test with a new URL
    print("\n\n📋 PART 2: Testing complete flow with new URL")
    success = test_url_fetch_and_review()
    
    print("\n" + "=" * 80)
    if success:
        print("✅ REVIEW FEATURE TEST PASSED")
    else:
        print("❌ REVIEW FEATURE TEST FAILED")
    print("=" * 80)
    
    sys.exit(0 if success else 1)
