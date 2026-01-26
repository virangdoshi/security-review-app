#!/usr/bin/env python3
"""
Test script to verify auto-analysis functionality for all document sources
"""
import asyncio
import aiohttp
import json
import time

BASE_URL = "http://localhost:8000"

async def test_url_auto_analysis():
    """Test auto-analysis for URL fetch"""
    print("🔗 Testing URL Auto-Analysis")
    print("=" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Test URL fetch with auto-analysis
        url = "https://example.com/test-document"
        payload = {"url": url}
        
        async with session.post(f"{BASE_URL}/api/fetch-document-by-url", json=payload) as resp:
            if resp.status == 200:
                result = await resp.json()
                print(f"✅ URL fetch successful")
                print(f"   Document ID: {result['document']['id']}")
                print(f"   Auto Analysis: {result['auto_analysis']['started']}")
                if result['auto_analysis']['started']:
                    print(f"   Analysis ID: {result['auto_analysis']['analysis_id']}")
                return result['auto_analysis']['started']
            else:
                print(f"❌ URL fetch failed: {resp.status}")
                return False

async def test_upload_auto_analysis():
    """Test auto-analysis for document upload"""
    print("\n📁 Testing Upload Auto-Analysis")
    print("=" * 50)
    
    # Create a simple test file
    test_content = """# Security Test Document

This is a test document for security analysis.

## Authentication
- OAuth 2.0 implementation
- JWT token validation

## Data Protection
- Encryption at rest
- TLS in transit
"""
    
    async with aiohttp.ClientSession() as session:
        # Upload document
        data = aiohttp.FormData()
        data.add_field('file', test_content, filename='test-security.md', content_type='text/markdown')
        data.add_field('document_type', 'markdown')
        
        async with session.post(f"{BASE_URL}/api/documents/upload", data=data) as resp:
            if resp.status == 200:
                result = await resp.json()
                print(f"✅ Upload successful")
                print(f"   Document ID: {result['id']}")
                print(f"   Auto Analysis: {result['auto_analysis']['started']}")
                if result['auto_analysis']['started']:
                    print(f"   Analysis ID: {result['auto_analysis']['analysis_id']}")
                return result['auto_analysis']['started']
            else:
                error_text = await resp.text()
                print(f"❌ Upload failed: {resp.status} - {error_text}")
                return False

async def test_search_auto_analysis():
    """Test auto-analysis for search and analyze"""
    print("\n🔍 Testing Search Auto-Analysis")
    print("=" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Search and auto-analyze
        payload = {"query": "security authentication"}
        
        async with session.post(f"{BASE_URL}/api/knowledge-integrations/search-and-analyze", json=payload) as resp:
            if resp.status == 200:
                result = await resp.json()
                print(f"✅ Search and analyze successful")
                print(f"   Success: {result['success']}")
                if result['success']:
                    print(f"   Document ID: {result['document']['id']}")
                    print(f"   Match Score: {result['match_score']:.3f}")
                    print(f"   Auto Analysis: {result['auto_analysis']['started']}")
                    if result['auto_analysis']['started']:
                        print(f"   Analysis ID: {result['auto_analysis']['analysis_id']}")
                return result['success'] and result['auto_analysis']['started']
            else:
                error_text = await resp.text()
                print(f"❌ Search and analyze failed: {resp.status} - {error_text}")
                return False

async def test_analysis_status():
    """Test checking analysis status"""
    print("\n📊 Testing Analysis Status Check")
    print("=" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Get recent analyses
        async with session.get(f"{BASE_URL}/api/analysis") as resp:
            if resp.status == 200:
                result = await resp.json()
                print(f"✅ Retrieved {len(result)} recent analyses")
                
                # Check status of most recent analysis
                if result:
                    latest = result[0]
                    print(f"   Latest Analysis ID: {latest['analysis_id']}")
                    print(f"   Document ID: {latest['document_id']}")
                    print(f"   Status: {latest.get('status', 'unknown')}")
                    return True
                else:
                    print("   No analyses found")
                    return False
            else:
                print(f"❌ Failed to get analyses: {resp.status}")
                return False

async def main():
    """Run all auto-analysis tests"""
    print("🧪 Auto-Analysis Feature Test Suite")
    print("=" * 60)
    
    # Check if server is running
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{BASE_URL}/health") as resp:
                if resp.status != 200:
                    print("❌ Server is not running or not healthy")
                    return
                print("✅ Server is healthy")
    except Exception as e:
        print(f"❌ Cannot connect to server: {e}")
        print("   Make sure the backend is running on http://localhost:8000")
        return
    
    # Run tests
    results = []
    
    try:
        results.append(("URL Auto-Analysis", await test_url_auto_analysis()))
    except Exception as e:
        print(f"❌ URL test error: {e}")
        results.append(("URL Auto-Analysis", False))
    
    try:
        results.append(("Upload Auto-Analysis", await test_upload_auto_analysis()))
    except Exception as e:
        print(f"❌ Upload test error: {e}")
        results.append(("Upload Auto-Analysis", False))
    
    try:
        results.append(("Search Auto-Analysis", await test_search_auto_analysis()))
    except Exception as e:
        print(f"❌ Search test error: {e}")
        results.append(("Search Auto-Analysis", False))
    
    try:
        results.append(("Analysis Status Check", await test_analysis_status()))
    except Exception as e:
        print(f"❌ Status check error: {e}")
        results.append(("Analysis Status Check", False))
    
    # Summary
    print("\n📋 Test Results Summary")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if success:
            passed += 1
    
    print(f"\n📊 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All auto-analysis features are working!")
    else:
        print("⚠️  Some auto-analysis features need attention")

if __name__ == "__main__":
    asyncio.run(main())
