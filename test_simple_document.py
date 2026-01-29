#!/usr/bin/env python3
"""
Test with a simple document that has actual content
"""
import requests
import time
import json

API_BASE = "http://localhost:8000"

# Create a simple markdown document content
simple_content = """
# Simple Security Review Document

## Overview
This is a simple web application with the following components:

### Components
1. **Web Frontend** - React application running on port 3000
2. **API Server** - Node.js Express server on port 8000  
3. **Database** - PostgreSQL database on port 5432

### Security Issues Found
1. **No Authentication** - API endpoints are not protected
2. **SQL Injection** - User input is not sanitized
3. **Cross-Site Scripting** - User input is displayed without escaping
4. **Insecure Direct Object References** - Users can access any record by ID

### Recommendations
- Implement JWT authentication
- Add input validation and sanitization
- Use parameterized queries
- Add authorization checks
"""

# Test upload with actual content
print("Testing with simple document content...")

# Step 1: Upload document
files = {'file': ('simple_security_doc.md', simple_content, 'text/markdown')}
data = {'document_type': 'markdown'}

response = requests.post(f"{API_BASE}/api/documents/upload", files=files, data=data)
if response.status_code != 200:
    print(f"❌ Upload failed: {response.status_code}")
    print(response.text)
    exit(1)

document = response.json()
document_id = document['id']
print(f"✅ Document uploaded: {document_id}")

# Step 2: Check if auto-analysis started
if 'auto_analysis' in document and document['auto_analysis'].get('started'):
    analysis_id = document['auto_analysis']['analysis_id']
    print(f"✅ Auto-analysis started: {analysis_id}")
else:
    print("❌ Auto-analysis did not start")
    exit(1)

# Step 3: Monitor analysis progress
print("⏳ Monitoring analysis progress...")
max_wait = 60
elapsed = 0

while elapsed < max_wait:
    response = requests.get(f"{API_BASE}/api/analysis/analyze/{analysis_id}")
    if response.status_code != 200:
        print(f"❌ Failed to get analysis: {response.status_code}")
        exit(1)
    
    analysis = response.json()
    status = analysis.get('status', 'unknown')
    findings_count = len(analysis.get('findings', []))
    
    print(f"   [{elapsed}s] Status: {status}, Findings: {findings_count}")
    
    if status == 'completed' and findings_count > 0:
        print(f"\n✅ ANALYSIS COMPLETED SUCCESSFULLY!")
        print(f"   Total findings: {findings_count}")
        print(f"   Confidence score: {analysis.get('confidence_score', 0)}")
        
        print(f"\n   Sample Findings:")
        for i, finding in enumerate(analysis['findings'][:3], 1):
            print(f"   {i}. [{finding.get('severity', 'N/A')}] {finding.get('title', 'N/A')}")
            print(f"      {finding.get('description', 'N/A')[:100]}...")
        
        print(f"\n🎉 Review feature is working with real findings!")
        exit(0)
    
    elif status == 'failed':
        print(f"\n❌ ANALYSIS FAILED")
        if findings_count > 0:
            print(f"   Error: {analysis['findings'][0].get('description', 'Unknown error')}")
        exit(1)
    
    time.sleep(3)
    elapsed += 3

print(f"\n❌ TIMEOUT: Analysis did not complete in {max_wait} seconds")
exit(1)
