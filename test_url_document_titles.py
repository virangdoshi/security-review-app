#!/usr/bin/env python3
"""
Test script to verify URL document title fix.
"""

import requests
import json
import time

API_BASE = "http://localhost:8000"

def test_url_document_analysis():
    """Test that URL documents show proper titles instead of 'Document url-{id}'"""
    
    # First, let's check if there are any existing analyses with URL documents
    print("🔍 Checking existing analyses...")
    
    try:
        response = requests.get(f"{API_BASE}/api/analysis/analyses")
        if response.status_code == 200:
            analyses = response.json()
            print(f"Found {len(analyses)} existing analyses")
            
            url_analyses = [a for a in analyses if a.get('document_id', '').startswith('url-')]
            print(f"Found {len(url_analyses)} URL document analyses")
            
            if url_analyses:
                for analysis in url_analyses[:3]:  # Check first 3
                    doc_id = analysis.get('document_id')
                    doc_title = analysis.get('document_title')
                    print(f"\n📄 Analysis ID: {analysis.get('id')}")
                    print(f"   Document ID: {doc_id}")
                    print(f"   Document Title: {doc_title}")
                    
                    # Check if title is still generic
                    if doc_title == f"Document {doc_id}" or doc_title.startswith("Document url-"):
                        print(f"   ❌ Still using generic title")
                        
                        # Get detailed analysis to see if title is fixed there
                        detail_response = requests.get(f"{API_BASE}/api/analysis/analyze/{analysis.get('id')}")
                        if detail_response.status_code == 200:
                            detail = detail_response.json()
                            updated_title = detail.get('document_title')
                            print(f"   📊 Detailed title: {updated_title}")
                            
                            if updated_title != doc_title:
                                print(f"   ✅ Title fixed in detailed view!")
                            else:
                                print(f"   ❌ Title still generic in detailed view")
                    else:
                        print(f"   ✅ Proper title displayed!")
            else:
                print("No URL document analyses found. Creating a test analysis...")
                
                # We could create a test URL document and analysis here
                # but for now let's just report that no existing ones were found
        else:
            print(f"❌ Failed to get analyses: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error testing URL document titles: {e}")

if __name__ == "__main__":
    test_url_document_analysis()
