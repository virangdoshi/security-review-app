#!/usr/bin/env python3
"""
Test script to verify the backend API is working
"""

import requests
import json
import sys

def test_api():
    base_url = "http://localhost:8000"
    
    print("🔍 Testing Backend API...")
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/", timeout=5)
        print(f"✅ Root endpoint: {response.status_code}")
    except Exception as e:
        print(f"❌ Root endpoint failed: {e}")
        return False
    
    # Test analyses endpoint
    try:
        response = requests.get(f"{base_url}/api/analysis/analyses", timeout=5)
        print(f"✅ Analyses endpoint: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"📊 Response data: {json.dumps(data, indent=2)[:200]}...")
        else:
            print(f"❌ Analyses endpoint returned: {response.text}")
    except Exception as e:
        print(f"❌ Analyses endpoint failed: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = test_api()
    sys.exit(0 if success else 1)
