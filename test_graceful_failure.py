#!/usr/bin/env python3
"""
Test script to verify graceful failure handling for analysis.
This script simulates various failure scenarios to ensure proper error handling.
"""

import asyncio
import sys
import os
import requests
import json
import time
from typing import Dict, Any

# Add the backend directory to the path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

class AnalysisFailureTest:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.test_results = []
        
    def log_test(self, test_name: str, success: bool, message: str, details: Dict[str, Any] = None):
        """Log test results"""
        result = {
            "test": test_name,
            "success": success,
            "message": message,
            "details": details or {},
            "timestamp": time.time()
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}: {message}")
        
        if details:
            for key, value in details.items():
                print(f"    {key}: {value}")
    
    async def test_invalid_document_id(self):
        """Test handling of invalid document ID"""
        try:
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                json={
                    "document_id": "invalid-document-id-12345",
                    "analysis_type": "security_review",
                    "options": {}
                },
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 404:
                self.log_test(
                    "Invalid Document ID",
                    True,
                    "Correctly returned 404 for invalid document",
                    {"status_code": response.status_code, "response": response.json()}
                )
                return True
            else:
                self.log_test(
                    "Invalid Document ID",
                    False,
                    f"Expected 404, got {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Invalid Document ID",
                False,
                f"Request failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    async def test_invalid_analysis_type(self):
        """Test handling of invalid analysis type"""
        try:
            # First get a valid document ID (we'll use a placeholder)
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                json={
                    "document_id": "test-doc-123",
                    "analysis_type": "invalid_type",
                    "options": {}
                },
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 400:
                self.log_test(
                    "Invalid Analysis Type",
                    True,
                    "Correctly returned 400 for invalid analysis type",
                    {"status_code": response.status_code, "response": response.json()}
                )
                return True
            else:
                self.log_test(
                    "Invalid Analysis Type",
                    False,
                    f"Expected 400, got {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Invalid Analysis Type",
                False,
                f"Request failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    async def test_empty_document_id(self):
        """Test handling of empty document ID"""
        try:
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                json={
                    "document_id": "",
                    "analysis_type": "security_review",
                    "options": {}
                },
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 400:
                self.log_test(
                    "Empty Document ID",
                    True,
                    "Correctly returned 400 for empty document ID",
                    {"status_code": response.status_code, "response": response.json()}
                )
                return True
            else:
                self.log_test(
                    "Empty Document ID",
                    False,
                    f"Expected 400, got {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Empty Document ID",
                False,
                f"Request failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    async def test_analysis_status_not_found(self):
        """Test handling of analysis status for non-existent analysis"""
        try:
            response = requests.get(
                f"{self.base_url}/api/analysis/analyze/non-existent-analysis/status"
            )
            
            if response.status_code == 404:
                self.log_test(
                    "Analysis Status Not Found",
                    True,
                    "Correctly returned 404 for non-existent analysis",
                    {"status_code": response.status_code}
                )
                return True
            else:
                self.log_test(
                    "Analysis Status Not Found",
                    False,
                    f"Expected 404, got {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Analysis Status Not Found",
                False,
                f"Request failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    async def test_analysis_result_not_found(self):
        """Test handling of analysis result for non-existent analysis"""
        try:
            response = requests.get(
                f"{self.base_url}/api/analysis/analyze/non-existent-analysis"
            )
            
            if response.status_code == 404:
                self.log_test(
                    "Analysis Result Not Found",
                    True,
                    "Correctly returned 404 for non-existent analysis",
                    {"status_code": response.status_code}
                )
                return True
            else:
                self.log_test(
                    "Analysis Result Not Found",
                    False,
                    f"Expected 404, got {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Analysis Result Not Found",
                False,
                f"Request failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    async def test_malformed_request(self):
        """Test handling of malformed JSON requests"""
        try:
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                data="invalid json",
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code in [400, 422]:
                self.log_test(
                    "Malformed Request",
                    True,
                    "Correctly returned error for malformed JSON",
                    {"status_code": response.status_code}
                )
                return True
            else:
                self.log_test(
                    "Malformed Request",
                    False,
                    f"Expected 400/422, got {response.status_code}",
                    {"status_code": response.status_code, "response": response.text}
                )
                return False
                
        except Exception as e:
            self.log_test(
                "Malformed Request",
                False,
                f"Request failed: {str(e)}",
                {"error": str(e)}
            )
            return False
    
    async def run_all_tests(self):
        """Run all failure handling tests"""
        print("🧪 Testing Graceful Failure Handling for Analysis")
        print("=" * 60)
        
        tests = [
            self.test_invalid_document_id,
            self.test_invalid_analysis_type,
            self.test_empty_document_id,
            self.test_analysis_status_not_found,
            self.test_analysis_result_not_found,
            self.test_malformed_request
        ]
        
        passed = 0
        total = len(tests)
        
        for test in tests:
            try:
                if await test():
                    passed += 1
            except Exception as e:
                print(f"❌ Test {test.__name__} crashed: {str(e)}")
        
        print("\n" + "=" * 60)
        print(f"📊 Test Results: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 All tests passed! Graceful failure handling is working correctly.")
        else:
            print("⚠️  Some tests failed. Review the error handling implementation.")
        
        # Print detailed results
        print("\n📋 Detailed Results:")
        for result in self.test_results:
            status = "✅" if result["success"] else "❌"
            print(f"{status} {result['test']}: {result['message']}")
        
        return passed == total

async def main():
    """Main test runner"""
    # Check if backend is running
    try:
        response = requests.get("http://localhost:8000/health", timeout=5)
        if response.status_code != 200:
            print("❌ Backend health check failed")
            return False
    except requests.exceptions.RequestException:
        print("❌ Backend is not running. Please start the backend first:")
        print("   cd backend && python -m uvicorn app.main:app --reload --port 8000")
        return False
    
    # Run tests
    tester = AnalysisFailureTest()
    success = await tester.run_all_tests()
    
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
