#!/usr/bin/env python3
"""
Final end-to-end security analysis testing script with synchronous mode
"""

import asyncio
import json
import time
import requests
import uuid
from datetime import datetime
from typing import Dict, Any, List

class FinalSecurityAnalysisTester:
    def __init__(self, base_url: str = "http://localhost:8000", frontend_url: str = "http://localhost:3000"):
        self.base_url = base_url
        self.frontend_url = frontend_url
        self.results = {
            "test_start_time": datetime.now().isoformat(),
            "api_tests": {},
            "frontend_tests": {},
            "performance_metrics": {},
            "errors": []
        }
        
    def log_step(self, step_name: str, duration: float, details: Dict[str, Any] = None):
        """Log a test step with timing"""
        self.results["performance_metrics"][step_name] = {
            "duration_seconds": round(duration, 3),
            "timestamp": datetime.now().isoformat(),
            **(details or {})
        }
        print(f"✓ {step_name}: {duration:.3f}s")
        
    def log_error(self, error_type: str, error_msg: str, details: Dict[str, Any] = None):
        """Log an error"""
        error_entry = {
            "type": error_type,
            "message": error_msg,
            "timestamp": datetime.now().isoformat(),
            **(details or {})
        }
        self.results["errors"].append(error_entry)
        print(f"✗ ERROR: {error_type} - {error_msg}")
        
    async def test_backend_health(self):
        """Test backend health endpoint"""
        print("\n=== Testing Backend Health ===")
        start_time = time.time()
        
        try:
            response = requests.get(f"{self.base_url}/health", timeout=10)
            duration = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                self.log_step("backend_health_check", duration, {
                    "status_code": response.status_code,
                    "response_data": data
                })
                return True
            else:
                self.log_error("backend_health", f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("backend_health", str(e), {"duration": duration})
            return False
            
    async def test_document_upload(self):
        """Test document upload endpoint"""
        print("\n=== Testing Document Upload ===")
        start_time = time.time()
        
        try:
            # Create a test document content
            test_content = """
# Security Architecture Design Document

## System Overview
Our web application consists of the following components:
- Frontend (React/Next.js)
- Backend API (Python/FastAPI)
- Database (PostgreSQL)
- Authentication Service

## Authentication Flow
1. User enters credentials
2. Frontend sends to backend
3. Backend validates with database
4. JWT token generated and returned

## Data Flow
- User data flows through API gateway
- Sensitive data encrypted at rest
- API calls authenticated via JWT

## Security Controls
- Input validation on all endpoints
- SQL injection protection
- XSS prevention
- CSRF tokens
            """
            
            # Upload document
            files = {'file': ('test_security_doc.md', test_content, 'text/markdown')}
            data = {'title': 'Test Security Document', 'description': 'Final E2E Test Document'}
            
            response = requests.post(
                f"{self.base_url}/api/documents/upload",
                files=files,
                data=data,
                timeout=30
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                doc_data = response.json()
                self.log_step("document_upload", duration, {
                    "status_code": response.status_code,
                    "document_id": doc_data.get("id"),
                    "document_title": doc_data.get("title")
                })
                return doc_data.get("id")
            else:
                self.log_error("document_upload", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("document_upload", str(e), {"duration": duration})
            return None
            
    async def test_synchronous_security_analysis(self, document_id: str):
        """Test synchronous security analysis - THE FINAL FIX"""
        print("\n=== Testing Synchronous Security Analysis ===")
        start_time = time.time()
        
        try:
            analysis_request = {
                "document_id": document_id,
                "analysis_type": "security",
                "options": {
                    "sync": True,  # Use synchronous mode
                    "detailed_analysis": True
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                json=analysis_request,
                timeout=60  # Allow more time for sync analysis
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                analysis_data = response.json()
                
                # Extract key metrics
                findings_count = len(analysis_data.get("findings", []))
                components_count = len(analysis_data.get("components", []))
                threats_count = len(analysis_data.get("threats", []))
                confidence_score = analysis_data.get("confidence_score", 0)
                
                self.log_step("synchronous_analysis", duration, {
                    "status_code": response.status_code,
                    "analysis_id": analysis_data.get("analysis_id"),
                    "document_id": analysis_data.get("document_id"),
                    "findings_count": findings_count,
                    "components_count": components_count,
                    "threats_count": threats_count,
                    "confidence_score": confidence_score,
                    "status": "completed"
                })
                
                return analysis_data
            else:
                self.log_error("synchronous_analysis", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("synchronous_analysis", str(e), {"duration": duration})
            return None
            
    async def test_analysis_results_retrieval(self, analysis_id: str):
        """Test retrieving analysis results"""
        print("\n=== Testing Analysis Results Retrieval ===")
        start_time = time.time()
        
        try:
            response = requests.get(
                f"{self.base_url}/api/analysis/analyze/{analysis_id}",
                timeout=15
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                results_data = response.json()
                
                # Extract key metrics
                findings_count = len(results_data.get("findings", []))
                components_count = len(results_data.get("components", []))
                threats_count = len(results_data.get("threats", []))
                confidence_score = results_data.get("confidence_score", 0)
                
                self.log_step("analysis_results_retrieval", duration, {
                    "status_code": response.status_code,
                    "findings_count": findings_count,
                    "components_count": components_count,
                    "threats_count": threats_count,
                    "confidence_score": confidence_score
                })
                return results_data
            else:
                self.log_error("results_retrieval", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("results_retrieval", str(e), {"duration": duration})
            return None
            
    async def test_analysis_status_endpoint(self, analysis_id: str):
        """Test analysis status endpoint"""
        print("\n=== Testing Analysis Status Endpoint ===")
        start_time = time.time()
        
        try:
            response = requests.get(
                f"{self.base_url}/api/analysis/analyze/{analysis_id}/status",
                timeout=10
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                status_data = response.json()
                
                self.log_step("analysis_status_endpoint", duration, {
                    "status_code": response.status_code,
                    "status": status_data.get("status"),
                    "findings_count": status_data.get("findings_count", 0),
                    "components_count": status_data.get("components_count", 0),
                    "confidence_score": status_data.get("confidence_score", 0)
                })
                return status_data
            else:
                self.log_error("analysis_status_endpoint", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("analysis_status_endpoint", str(e), {"duration": duration})
            return None
            
    async def test_frontend_access(self):
        """Test frontend accessibility"""
        print("\n=== Testing Frontend Access ===")
        start_time = time.time()
        
        try:
            response = requests.get(self.frontend_url, timeout=10)
            duration = time.time() - start_time
            
            if response.status_code == 200:
                self.log_step("frontend_access", duration, {
                    "status_code": response.status_code,
                    "content_length": len(response.text)
                })
                return True
            else:
                self.log_error("frontend_access", f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("frontend_access", str(e), {"duration": duration})
            return False
            
    async def test_cleanup_stuck_analyses(self):
        """Test cleanup endpoint for stuck analyses"""
        print("\n=== Testing Cleanup Stuck Analyses ===")
        start_time = time.time()
        
        try:
            response = requests.post(
                f"{self.base_url}/api/analysis/cleanup-stuck-analyses",
                timeout=30
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                cleanup_data = response.json()
                self.log_step("cleanup_stuck_analyses", duration, {
                    "status_code": response.status_code,
                    "message": cleanup_data.get("message")
                })
                return True
            else:
                self.log_error("cleanup_stuck_analyses", f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("cleanup_stuck_analyses", str(e), {"duration": duration})
            return False
            
    async def run_final_test_suite(self):
        """Run the complete final test suite"""
        print("🚀 Starting FINAL End-to-End Security Analysis Test Suite")
        print("=" * 70)
        
        overall_start_time = time.time()
        
        # Step 1: Backend Health Check
        if not await self.test_backend_health():
            print("❌ Backend health check failed. Aborting tests.")
            return self.results
            
        # Step 2: Frontend Access Check
        await self.test_frontend_access()
        
        # Step 3: Cleanup any stuck analyses
        await self.test_cleanup_stuck_analyses()
        
        # Step 4: Document Upload
        document_id = await self.test_document_upload()
        if not document_id:
            print("❌ Document upload failed. Aborting analysis tests.")
            return self.results
            
        # Step 5: Synchronous Security Analysis (THE FINAL FIX)
        analysis_result = await self.test_synchronous_security_analysis(document_id)
        if not analysis_result:
            print("❌ Synchronous analysis failed.")
            return self.results
            
        analysis_id = analysis_result.get("analysis_id")
        
        # Step 6: Results Retrieval
        results = await self.test_analysis_results_retrieval(analysis_id)
        if not results:
            print("❌ Results retrieval failed.")
            return self.results
            
        # Step 7: Status Endpoint
        status = await self.test_analysis_status_endpoint(analysis_id)
        
        # Calculate overall metrics
        overall_duration = time.time() - overall_start_time
        self.results["total_test_duration"] = round(overall_duration, 3)
        self.results["test_completion_time"] = datetime.now().isoformat()
        
        # Performance summary
        analysis_time = self.results["performance_metrics"].get("synchronous_analysis", {}).get("duration_seconds", 0)
        upload_time = self.results["performance_metrics"].get("document_upload", {}).get("duration_seconds", 0)
        retrieval_time = self.results["performance_metrics"].get("analysis_results_retrieval", {}).get("duration_seconds", 0)
        
        print("\n" + "=" * 70)
        print("🎉 FINAL TEST RESULTS SUMMARY")
        print("=" * 70)
        print(f"✅ Total Test Duration: {overall_duration:.3f}s")
        print(f"✅ Document Upload: {upload_time:.3f}s")
        print(f"✅ Synchronous Analysis: {analysis_time:.3f}s")
        print(f"✅ Results Retrieval: {retrieval_time:.3f}s")
        print(f"✅ Findings Generated: {len(results.get('findings', []))}")
        print(f"✅ Components Identified: {len(results.get('components', []))}")
        print(f"✅ Threats Identified: {len(results.get('threats', []))}")
        print(f"✅ Confidence Score: {results.get('confidence_score', 0):.2f}")
        
        # Performance analysis
        print(f"\n🔍 PERFORMANCE ANALYSIS")
        print("-" * 30)
        print(f"Upload Speed: {upload_time:.3f}s {'✅ Fast' if upload_time < 0.1 else '⚠️ Slow'}")
        print(f"Analysis Speed: {analysis_time:.3f}s {'✅ Fast' if analysis_time < 30 else '⚠️ Slow'}")
        print(f"Retrieval Speed: {retrieval_time:.3f}s {'✅ Fast' if retrieval_time < 0.1 else '⚠️ Slow'}")
        
        # Success criteria check
        success_criteria = {
            "analysis_completed": len(results.get('findings', [])) > 0,
            "components_found": len(results.get('components', [])) > 0,
            "confidence_good": results.get('confidence_score', 0) > 0.5,
            "no_errors": len(self.results["errors"]) == 0
        }
        
        print(f"\n📋 SUCCESS CRITERIA")
        print("-" * 30)
        for criterion, passed in success_criteria.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"{criterion.replace('_', ' ').title()}: {status}")
        
        overall_success = all(success_criteria.values())
        
        if self.results["errors"]:
            print(f"\n⚠️  Errors Encountered: {len(self.results['errors'])}")
            for error in self.results["errors"]:
                print(f"   - {error['type']}: {error['message']}")
        
        if overall_success:
            print(f"\n🎉 ALL TESTS PASSED! Security analysis feature is working correctly!")
        else:
            print(f"\n⚠️  Some tests failed. Review results above.")
            
        self.results["overall_success"] = overall_success
        return self.results
        
    def save_results(self, filename: str = "final_security_analysis_test_results.json"):
        """Save test results to file"""
        with open(filename, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n💾 Results saved to {filename}")

async def main():
    """Main test execution"""
    tester = FinalSecurityAnalysisTester()
    results = await tester.run_final_test_suite()
    tester.save_results()
    return results

if __name__ == "__main__":
    asyncio.run(main())
