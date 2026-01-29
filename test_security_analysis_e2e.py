#!/usr/bin/env python3
"""
End-to-end security analysis testing script with timing measurements
"""

import asyncio
import json
import time
import requests
import uuid
from datetime import datetime
from typing import Dict, Any, List

class SecurityAnalysisTester:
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
            data = {'title': 'Test Security Document', 'description': 'E2E Test Document'}
            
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
            
    async def test_security_analysis_initiation(self, document_id: str):
        """Test security analysis initiation"""
        print("\n=== Testing Security Analysis Initiation ===")
        start_time = time.time()
        
        try:
            analysis_request = {
                "document_id": document_id,
                "analysis_type": "security",
                "options": {
                    "include_threat_modeling": True,
                    "detailed_analysis": True
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                json=analysis_request,
                timeout=30
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                analysis_data = response.json()
                self.log_step("analysis_initiation", duration, {
                    "status_code": response.status_code,
                    "analysis_id": analysis_data.get("analysis_id"),
                    "document_id": analysis_data.get("document_id"),
                    "status": "started"
                })
                return analysis_data.get("analysis_id")
            else:
                self.log_error("analysis_initiation", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("analysis_initiation", str(e), {"duration": duration})
            return None
            
    async def test_analysis_status_polling(self, analysis_id: str, max_wait_time: int = 120):
        """Test analysis status polling with timing"""
        print("\n=== Testing Analysis Status Polling ===")
        poll_start_time = time.time()
        
        try:
            poll_count = 0
            while True:
                poll_start = time.time()
                response = requests.get(
                    f"{self.base_url}/api/analysis/analyze/{analysis_id}/status",
                    timeout=10
                )
                poll_duration = time.time() - poll_start
                poll_count += 1
                
                if response.status_code == 200:
                    status_data = response.json()
                    current_status = status_data.get("status", "unknown")
                    
                    print(f"  Poll {poll_count}: {current_status} ({poll_duration:.3f}s)")
                    
                    if current_status in ["completed", "failed"]:
                        total_poll_time = time.time() - poll_start_time
                        self.log_step("analysis_status_polling", total_poll_time, {
                            "final_status": current_status,
                            "poll_count": poll_count,
                            "max_wait_time": max_wait_time
                        })
                        return status_data
                        
                elif response.status_code == 404:
                    # Try getting the analysis directly - might be completed already
                    print(f"  Status endpoint not found, checking if analysis is complete...")
                    result_response = requests.get(
                        f"{self.base_url}/api/analysis/analyze/{analysis_id}",
                        timeout=10
                    )
                    if result_response.status_code == 200:
                        result_data = result_response.json()
                        if result_data.get("findings"):  # Has results, so it's complete
                            total_poll_time = time.time() - poll_start_time
                            self.log_step("analysis_status_polling", total_poll_time, {
                                "final_status": "completed",
                                "poll_count": poll_count,
                                "method": "direct_result_check"
                            })
                            return {"status": "completed", "analysis_data": result_data}
                    
                    self.log_error("status_polling", f"Status code: {response.status_code}")
                    return None
                else:
                    self.log_error("status_polling", f"Status code: {response.status_code}")
                    return None
                    
                # Check if we've exceeded max wait time
                if time.time() - poll_start_time > max_wait_time:
                    self.log_error("status_polling", "Timeout exceeded", {
                        "waited_seconds": max_wait_time,
                        "poll_count": poll_count
                    })
                    return None
                    
                # Wait before next poll
                await asyncio.sleep(2)
                
        except Exception as e:
            total_poll_time = time.time() - poll_start_time
            self.log_error("status_polling", str(e), {"duration": total_poll_time})
            return None
            
    async def test_analysis_results_retrieval(self, analysis_id: str):
        """Test retrieving final analysis results"""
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
                    "confidence_score": confidence_score,
                    "analysis_metadata": results_data.get("analysis_metadata", {})
                })
                return results_data
            else:
                self.log_error("results_retrieval", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("results_retrieval", str(e), {"duration": duration})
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
            
    async def test_api_endpoints_list(self):
        """Test listing available API endpoints"""
        print("\n=== Testing API Endpoints List ===")
        start_time = time.time()
        
        try:
            # Test the correct endpoint path based on router definition
            response = requests.get(f"{self.base_url}/api/analysis/analyses", timeout=10)
            duration = time.time() - start_time
            
            if response.status_code == 200:
                analyses = response.json()
                self.log_step("api_analyses_list", duration, {
                    "status_code": response.status_code,
                    "analyses_count": len(analyses)
                })
                return True
            else:
                # Try alternative endpoint patterns
                print(f"  Primary endpoint returned {response.status_code}, trying alternatives...")
                alternatives = [
                    "/api/analysis/analyze",  # Just the base analyze endpoint
                    "/api/analysis/"         # Base analysis path
                ]
                
                for alt_path in alternatives:
                    alt_response = requests.get(f"{self.base_url}{alt_path}", timeout=10)
                    if alt_response.status_code == 200:
                        self.log_step("api_analyses_list_alternative", duration, {
                            "status_code": alt_response.status_code,
                            "working_path": alt_path
                        })
                        return True
                
                self.log_error("api_analyses_list", f"All endpoints failed, primary: {response.status_code}")
                return False
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("api_analyses_list", str(e), {"duration": duration})
            return False
            
    async def run_full_test_suite(self):
        """Run the complete end-to-end test suite"""
        print("🚀 Starting End-to-End Security Analysis Test Suite")
        print("=" * 60)
        
        overall_start_time = time.time()
        
        # Step 1: Backend Health Check
        if not await self.test_backend_health():
            print("❌ Backend health check failed. Aborting tests.")
            return self.results
            
        # Step 2: Frontend Access Check
        await self.test_frontend_access()
        
        # Step 3: API Endpoints Check
        await self.test_api_endpoints_list()
        
        # Step 4: Document Upload
        document_id = await self.test_document_upload()
        if not document_id:
            print("❌ Document upload failed. Aborting analysis tests.")
            return self.results
            
        # Step 5: Security Analysis Initiation
        analysis_id = await self.test_security_analysis_initiation(document_id)
        if not analysis_id:
            print("❌ Analysis initiation failed.")
            return self.results
            
        # Step 6: Analysis Status Polling
        status_result = await self.test_analysis_status_polling(analysis_id)
        if not status_result or status_result.get("status") == "failed":
            print("❌ Analysis failed or status polling error.")
            return self.results
            
        # Step 7: Results Retrieval
        results = await self.test_analysis_results_retrieval(analysis_id)
        if not results:
            print("❌ Results retrieval failed.")
            return self.results
            
        # Calculate overall metrics
        overall_duration = time.time() - overall_start_time
        self.results["total_test_duration"] = round(overall_duration, 3)
        self.results["test_completion_time"] = datetime.now().isoformat()
        
        # Performance summary
        total_analysis_time = self.results["performance_metrics"].get("analysis_status_polling", {}).get("duration_seconds", 0)
        upload_time = self.results["performance_metrics"].get("document_upload", {}).get("duration_seconds", 0)
        initiation_time = self.results["performance_metrics"].get("analysis_initiation", {}).get("duration_seconds", 0)
        
        print("\n" + "=" * 60)
        print("📊 TEST RESULTS SUMMARY")
        print("=" * 60)
        print(f"✅ Total Test Duration: {overall_duration:.3f}s")
        print(f"✅ Document Upload: {upload_time:.3f}s")
        print(f"✅ Analysis Initiation: {initiation_time:.3f}s")
        print(f"✅ Analysis Completion: {total_analysis_time:.3f}s")
        print(f"✅ Findings Generated: {len(results.get('findings', []))}")
        print(f"✅ Components Identified: {len(results.get('components', []))}")
        print(f"✅ Threats Identified: {len(results.get('threats', []))}")
        print(f"✅ Confidence Score: {results.get('confidence_score', 0):.2f}")
        
        if self.results["errors"]:
            print(f"\n⚠️  Errors Encountered: {len(self.results['errors'])}")
            for error in self.results["errors"]:
                print(f"   - {error['type']}: {error['message']}")
        else:
            print("\n🎉 All tests completed successfully!")
            
        return self.results
        
    def save_results(self, filename: str = "security_analysis_e2e_test_results.json"):
        """Save test results to file"""
        with open(filename, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n💾 Results saved to {filename}")

async def main():
    """Main test execution"""
    tester = SecurityAnalysisTester()
    results = await tester.run_full_test_suite()
    tester.save_results()
    return results

if __name__ == "__main__":
    asyncio.run(main())
