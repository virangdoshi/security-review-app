#!/usr/bin/env python3
"""
Simplified end-to-end security analysis testing script with timing measurements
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
            
    async def test_analysis_completion_with_polling(self, analysis_id: str, max_wait_time: int = 120):
        """Test analysis completion with enhanced polling and timing"""
        print("\n=== Testing Analysis Completion ===")
        poll_start_time = time.time()
        
        try:
            poll_count = 0
            last_findings_count = 0
            completion_detected = False
            
            while True:
                poll_start = time.time()
                response = requests.get(
                    f"{self.base_url}/api/analysis/analyze/{analysis_id}",
                    timeout=15
                )
                poll_duration = time.time() - poll_start
                poll_count += 1
                
                if response.status_code == 200:
                    result_data = response.json()
                    findings_count = len(result_data.get("findings", []))
                    components_count = len(result_data.get("components", []))
                    threats_count = len(result_data.get("threats", []))
                    confidence_score = result_data.get("confidence_score", 0)
                    
                    # Check if analysis is complete by looking for actual results
                    if findings_count > 0 or components_count > 0 or threats_count > 0:
                        if findings_count > last_findings_count:
                            print(f"  Poll {poll_count}: Progress - {findings_count} findings, {components_count} components ({poll_duration:.3f}s)")
                            last_findings_count = findings_count
                        
                        # Consider complete if we have substantial results and confidence
                        if findings_count >= 3 and confidence_score > 0.5:
                            completion_detected = True
                            total_poll_time = time.time() - poll_start_time
                            self.log_step("analysis_completion", total_poll_time, {
                                "final_status": "completed",
                                "poll_count": poll_count,
                                "findings_count": findings_count,
                                "components_count": components_count,
                                "threats_count": threats_count,
                                "confidence_score": confidence_score,
                                "method": "result_content_analysis"
                            })
                            return result_data
                    else:
                        print(f"  Poll {poll_count}: Waiting for results... ({poll_duration:.3f}s)")
                        
                else:
                    print(f"  Poll {poll_count}: HTTP {response.status_code} ({poll_duration:.3f}s)")
                    
                # Check if we've exceeded max wait time
                if time.time() - poll_start_time > max_wait_time:
                    total_poll_time = time.time() - poll_start_time
                    if completion_detected:
                        # Return partial results if we detected some progress
                        self.log_step("analysis_completion_timeout", total_poll_time, {
                            "final_status": "partial",
                            "poll_count": poll_count,
                            "last_findings_count": last_findings_count
                        })
                        return result_data if 'result_data' in locals() else None
                    else:
                        self.log_error("analysis_completion", "Timeout exceeded", {
                            "waited_seconds": max_wait_time,
                            "poll_count": poll_count
                        })
                        return None
                    
                # Wait before next poll (longer intervals as we progress)
                wait_time = min(2 + poll_count * 0.5, 8)  # Progressive backoff
                await asyncio.sleep(wait_time)
                
        except Exception as e:
            total_poll_time = time.time() - poll_start_time
            self.log_error("analysis_completion", str(e), {"duration": total_poll_time})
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
            
    async def test_api_discovery(self):
        """Test API endpoint discovery"""
        print("\n=== Testing API Discovery ===")
        start_time = time.time()
        
        try:
            response = requests.get(f"{self.base_url}/openapi.json", timeout=10)
            duration = time.time() - start_time
            
            if response.status_code == 200:
                openapi_data = response.json()
                endpoints = list(openapi_data.get("paths", {}).keys())
                
                self.log_step("api_discovery", duration, {
                    "status_code": response.status_code,
                    "endpoints_count": len(endpoints),
                    "available_endpoints": endpoints
                })
                return True
            else:
                self.log_error("api_discovery", f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("api_discovery", str(e), {"duration": duration})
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
            
        # Step 2: API Discovery
        await self.test_api_discovery()
        
        # Step 3: Frontend Access Check
        await self.test_frontend_access()
        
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
            
        # Step 6: Analysis Completion with Polling
        results = await self.test_analysis_completion_with_polling(analysis_id)
        if not results:
            print("❌ Analysis completion failed or timed out.")
            return self.results
            
        # Calculate overall metrics
        overall_duration = time.time() - overall_start_time
        self.results["total_test_duration"] = round(overall_duration, 3)
        self.results["test_completion_time"] = datetime.now().isoformat()
        
        # Performance summary
        analysis_time = self.results["performance_metrics"].get("analysis_completion", {}).get("duration_seconds", 0)
        upload_time = self.results["performance_metrics"].get("document_upload", {}).get("duration_seconds", 0)
        initiation_time = self.results["performance_metrics"].get("analysis_initiation", {}).get("duration_seconds", 0)
        
        print("\n" + "=" * 60)
        print("📊 TEST RESULTS SUMMARY")
        print("=" * 60)
        print(f"✅ Total Test Duration: {overall_duration:.3f}s")
        print(f"✅ Document Upload: {upload_time:.3f}s")
        print(f"✅ Analysis Initiation: {initiation_time:.3f}s")
        print(f"✅ Analysis Completion: {analysis_time:.3f}s")
        print(f"✅ Findings Generated: {len(results.get('findings', []))}")
        print(f"✅ Components Identified: {len(results.get('components', []))}")
        print(f"✅ Threats Identified: {len(results.get('threats', []))}")
        print(f"✅ Confidence Score: {results.get('confidence_score', 0):.2f}")
        
        # Performance analysis
        print(f"\n🔍 PERFORMANCE ANALYSIS")
        print("-" * 30)
        print(f"Upload Speed: {upload_time:.3f}s (fast if <0.1s)")
        print(f"Initiation Speed: {initiation_time:.3f}s (fast if <0.5s)")
        print(f"Analysis Speed: {analysis_time:.3f}s (fast if <30s)")
        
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
