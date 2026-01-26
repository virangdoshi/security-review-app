#!/usr/bin/env python3
"""
Simple test script to check API connectivity
"""
import requests
import json
import sys

def test_api():
    base_url = "http://localhost:8000"
    
    print("🔍 Testing API connectivity...")
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        print(f"Health check: {response.status_code}")
        if response.status_code == 200:
            print(f"Health response: {response.json()}")
        else:
            print(f"Health failed: {response.text}")
    except Exception as e:
        print(f"Health check error: {e}")
        return False
    
    # Test analyses endpoint
    try:
        response = requests.get(f"{base_url}/api/analysis/analyses?skip=0&limit=10", timeout=10)
        print(f"Analyses endpoint: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Analyses count: {len(data)}")
            if data:
                print(f"First analysis ID: {data[0].get('analysis_id', 'N/A')}")
            return True
        else:
            print(f"Analyses failed: {response.text}")
            return False
    except Exception as e:
        print(f"Analyses endpoint error: {e}")
        return False

if __name__ == "__main__":
    success = test_api()
    sys.exit(0 if success else 1)
