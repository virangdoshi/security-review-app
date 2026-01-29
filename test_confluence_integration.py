#!/usr/bin/env python3
"""
Confluence Integration Security Analysis Test
Tests the complete end-to-end flow using authenticated Confluence integration
"""

import asyncio
import json
import time
import requests
from datetime import datetime
from typing import Dict, Any

class ConfluenceIntegrationTester:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.results = {
            "test_start_time": datetime.now().isoformat(),
            "confluence_integration": {},
            "analysis_results": {},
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
        
    async def test_confluence_fetch(self):
        """Test fetching document from Confluence"""
        print("\n=== Testing Confluence Document Fetch ===")
        start_time = time.time()
        
        confluence_url = "https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/33259521/Design+Doc+Microservices+Architecture+Migration"
        
        try:
            fetch_request = {
                "url": confluence_url,
                "title": "Design Doc Microservices Architecture Migration",
                "description": "Confluence design document for microservices migration"
            }
            
            response = requests.post(
                f"{self.base_url}/api/documents/fetch",
                json=fetch_request,
                timeout=60  # Allow more time for Confluence fetch
            )
            
            duration = time.time() - start_time
            
            if response.status_code == 200:
                doc_data = response.json()
                self.log_step("confluence_fetch", duration, {
                    "status_code": response.status_code,
                    "document_id": doc_data.get("id"),
                    "document_title": doc_data.get("title"),
                    "document_type": doc_data.get("document_type"),
                    "content_length": len(doc_data.get("content", "")) if doc_data.get("content") else 0
                })
                return doc_data.get("id")
            else:
                self.log_error("confluence_fetch", f"Status code: {response.status_code}")
                return None
                
        except Exception as e:
            duration = time.time() - start_time
            self.log_error("confluence_fetch", str(e), {"duration": duration})
            return None
            
    async def test_synchronous_analysis(self, document_id: str):
        """Test synchronous security analysis on Confluence document"""
        print("\n=== Testing Synchronous Security Analysis ===")
        start_time = time.time()
        
        try:
            analysis_request = {
                "document_id": document_id,
                "analysis_type": "security",
                "options": {
                    "sync": True,
                    "detailed_analysis": True,
                    "include_threat_modeling": True
                }
            }
            
            response = requests.post(
                f"{self.base_url}/api/analysis/analyze",
                json=analysis_request,
                timeout=120  # Allow more time for complex analysis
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
                    "status": analysis_data.get("status", "unknown")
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
            
    async def test_backend_health(self):
        """Test backend health"""
        print("\n=== Testing Backend Health ===")
        start_time = time.time()
        
        try:
            response = requests.get(f"{self.base_url}/health", timeout=10)
            duration = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                self.log_step("backend_health", duration, {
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
            
    async def run_confluence_integration_test(self):
        """Run the complete Confluence integration test"""
        print("🚀 Starting Confluence Integration Security Analysis Test")
        print("=" * 70)
        
        overall_start_time = time.time()
        
        # Step 1: Backend Health Check
        if not await self.test_backend_health():
            print("❌ Backend health check failed. Aborting test.")
            return self.results
            
        # Step 2: Fetch Document from Confluence
        document_id = await self.test_confluence_fetch()
        if not document_id:
            print("❌ Confluence fetch failed. Aborting analysis test.")
            return self.results
            
        # Step 3: Synchronous Security Analysis
        analysis_result = await self.test_synchronous_analysis(document_id)
        if not analysis_result:
            print("❌ Synchronous analysis failed.")
            return self.results
            
        analysis_id = analysis_result.get("analysis_id")
        
        # Step 4: Results Retrieval
        results = await self.test_analysis_results_retrieval(analysis_id)
        if not results:
            print("❌ Results retrieval failed.")
            return self.results
            
        # Step 5: Status Endpoint
        status = await self.test_analysis_status_endpoint(analysis_id)
        
        # Calculate overall metrics
        overall_duration = time.time() - overall_start_time
        self.results["total_test_duration"] = round(overall_duration, 3)
        self.results["test_completion_time"] = datetime.now().isoformat()
        
        # Performance summary
        fetch_time = self.results["performance_metrics"].get("confluence_fetch", {}).get("duration_seconds", 0)
        analysis_time = self.results["performance_metrics"].get("synchronous_analysis", {}).get("duration_seconds", 0)
        retrieval_time = self.results["performance_metrics"].get("analysis_results_retrieval", {}).get("duration_seconds", 0)
        
        print("\n" + "=" * 70)
        print("🎉 CONFLUENCE INTEGRATION TEST RESULTS")
        print("=" * 70)
        print(f"✅ Total Test Duration: {overall_duration:.3f}s")
        print(f"✅ Confluence Document Fetch: {fetch_time:.3f}s")
        print(f"✅ Synchronous Analysis: {analysis_time:.3f}s")
        print(f"✅ Results Retrieval: {retrieval_time:.3f}s")
        print(f"✅ Findings Generated: {len(results.get('findings', []))}")
        print(f"✅ Components Identified: {len(results.get('components', []))}")
        print(f"✅ Threats Identified: {len(results.get('threats', []))}")
        print(f"✅ Confidence Score: {results.get('confidence_score', 0):.2f}")
        
        # Performance analysis
        print(f"\n🔍 PERFORMANCE ANALYSIS")
        print("-" * 30)
        print(f"Confluence Fetch Speed: {fetch_time:.3f}s {'✅ Fast' if fetch_time < 10 else '⚠️ Slow'}")
        print(f"Analysis Speed: {analysis_time:.3f}s {'✅ Fast' if analysis_time < 30 else '⚠️ Slow'}")
        print(f"Retrieval Speed: {retrieval_time:.3f}s {'✅ Fast' if retrieval_time < 0.1 else '⚠️ Slow'}")
        
        # Success criteria check
        success_criteria = {
            "confluence_fetch": document_id is not None,
            "analysis_completed": len(results.get('findings', [])) > 0,
            "components_found": len(results.get('components', [])) > 0,
            "threats_identified": len(results.get('threats', [])) > 0,
            "confidence_good": results.get('confidence_score', 0) > 0.5,
            "no_errors": len(self.results["errors"]) == 0
        }
        
        print(f"\n📋 SUCCESS CRITERIA")
        print("-" * 30)
        for criterion, passed in success_criteria.items():
            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"{criterion.replace('_', ' ').title()}: {status}")
        
        overall_success = all(success_criteria.values())
        
        # Display sample results
        print(f"\n📋 SAMPLE ANALYSIS RESULTS")
        print("-" * 30)
        
        findings = results.get('findings', [])
        if findings:
            print(f"Top Finding: {findings[0].get('title', 'N/A')}")
            print(f"Severity: {findings[0].get('severity', 'N/A')}")
            print(f"Recommendation: {findings[0].get('recommendation', 'N/A')[:100]}...")
        
        components = results.get('components', [])
        if components:
            print(f"\nComponent: {components[0].get('name', 'N/A')}")
            print(f"Type: {components[0].get('type', 'N/A')}")
            print(f"Description: {components[0].get('description', 'N/A')[:100]}...")
        
        threats = results.get('threats', [])
        if threats:
            print(f"\nThreat: {threats[0].get('category', 'N/A')}")
            print(f"Description: {threats[0].get('description', 'N/A')[:100]}...")
            print(f"Mitigation: {threats[0].get('mitigation', 'N/A')[:100]}...")
        
        if self.results["errors"]:
            print(f"\n⚠️  Errors Encountered: {len(self.results['errors'])}")
            for error in self.results["errors"]:
                print(f"   - {error['type']}: {error['message']}")
        
        if overall_success:
            print(f"\n🎉 ALL TESTS PASSED! Confluence integration is working perfectly!")
        else:
            print(f"\n⚠️  Some tests failed. Review results above.")
            
        self.results["overall_success"] = overall_success
        return self.results
        
    def save_results(self, filename: str = "confluence_integration_test_results.json"):
        """Save test results to file"""
        with open(filename, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n💾 Results saved to {filename}")

async def main():
    """Main test execution"""
    tester = ConfluenceIntegrationTester()
    results = await tester.run_confluence_integration_test()
    tester.save_results()
    return results

if __name__ == "__main__":
    asyncio.run(main())
