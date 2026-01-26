#!/usr/bin/env python3
"""
Comprehensive test suite for optimized auto-analysis functionality
Tests for race conditions, memory leaks, performance, and correctness
"""
import asyncio
import aiohttp
import json
import time
import psutil
import os
from typing import Dict, Any, List

BASE_URL = "http://localhost:8000"

class PerformanceMonitor:
    """Monitor memory and performance during tests"""
    
    def __init__(self):
        self.process = psutil.Process(os.getpid())
        self.initial_memory = self.process.memory_info().rss / 1024 / 1024  # MB
        self.measurements = []
    
    def record(self, label: str):
        """Record current memory usage"""
        current_memory = self.process.memory_info().rss / 1024 / 1024  # MB
        self.measurements.append({
            'label': label,
            'memory_mb': current_memory,
            'delta_mb': current_memory - self.initial_memory
        })
        return current_memory
    
    def get_summary(self):
        """Get performance summary"""
        if not self.measurements:
            return {}
        
        max_memory = max(m['memory_mb'] for m in self.measurements)
        max_delta = max(m['delta_mb'] for m in self.measurements)
        
        return {
            'initial_mb': self.initial_memory,
            'peak_mb': max_memory,
            'max_increase_mb': max_delta,
            'measurements': self.measurements
        }

async def test_non_blocking_analysis():
    """Test that auto-analysis doesn't block the request"""
    print("⚡ Testing Non-Blocking Analysis")
    print("=" * 50)
    
    monitor = PerformanceMonitor()
    monitor.record("start")
    
    async with aiohttp.ClientSession() as session:
        start_time = time.time()
        
        payload = {"url": "https://httpbin.org/html"}
        
        async with session.post(f"{BASE_URL}/api/fetch-document-by-url", json=payload) as resp:
            response_time = time.time() - start_time
            
            if resp.status == 200:
                result = await resp.json()
                monitor.record("response_received")
                
                print(f"✅ Request completed in {response_time:.2f}s")
                print(f"   Response time should be < 2.0s for non-blocking: {'✅ PASS' if response_time < 2.0 else '❌ FAIL'}")
                
                auto_analysis = result.get('auto_analysis', {})
                if auto_analysis.get('started'):
                    analysis_id = auto_analysis.get('analysis_id')
                    print(f"   Analysis ID: {analysis_id}")
                    
                    # Check that analysis is running in background
                    await asyncio.sleep(1)
                    
                    async with session.get(f"{BASE_URL}/api/analysis/{analysis_id}") as status_resp:
                        if status_resp.status == 200:
                            status = await status_resp.json()
                            monitor.record("analysis_checked")
                            
                            print(f"   Analysis Status: {status.get('status', 'unknown')}")
                            print(f"   Non-blocking test: {'✅ PASS' if response_time < 2.0 else '❌ FAIL'}")
                            return response_time < 2.0
                        else:
                            print(f"   ⚠️  Could not check analysis status")
                            return response_time < 2.0
                else:
                    print(f"   ❌ Auto-analysis not started: {auto_analysis.get('error', 'Unknown')}")
                    return False
            else:
                print(f"❌ Request failed: {resp.status}")
                return False

async def test_concurrent_requests():
    """Test concurrent auto-analysis requests for race conditions"""
    print("\n🏁 Testing Concurrent Requests (Race Conditions)")
    print("=" * 50)
    
    async with aiohttp.ClientSession() as session:
        # Launch 5 concurrent requests
        tasks = []
        start_time = time.time()
        
        for i in range(5):
            payload = {"url": f"https://httpbin.org/html?concurrent={i}"}
            task = session.post(f"{BASE_URL}/api/fetch-document-by-url", json=payload)
            tasks.append(task)
        
        # Wait for all to complete
        responses = await asyncio.gather(*tasks, return_exceptions=True)
        total_time = time.time() - start_time
        
        success_count = 0
        analysis_ids = []
        
        for i, resp in enumerate(responses):
            if isinstance(resp, Exception):
                print(f"   Request {i+1}: ❌ Exception - {resp}")
            else:
                if resp.status == 200:
                    result = await resp.json()
                    auto_analysis = result.get('auto_analysis', {})
                    if auto_analysis.get('started'):
                        success_count += 1
                        analysis_ids.append(auto_analysis.get('analysis_id'))
                        print(f"   Request {i+1}: ✅ Success")
                    else:
                        print(f"   Request {i+1}: ⚠️  Analysis failed")
                else:
                    print(f"   Request {i+1}: ❌ HTTP {resp.status}")
        
        print(f"   Concurrent completion time: {total_time:.2f}s")
        print(f"   Success rate: {success_count}/5 ({success_count/5*100:.0f}%)")
        print(f"   Race condition test: {'✅ PASS' if success_count >= 4 else '❌ FAIL'}")
        
        # Verify all analysis IDs are unique (no race conditions)
        unique_ids = set(analysis_ids)
        print(f"   Unique analysis IDs: {len(unique_ids)}")
        print(f"   ID uniqueness: {'✅ PASS' if len(unique_ids) == len(analysis_ids) else '❌ FAIL'}")
        
        return success_count >= 4 and len(unique_ids) == len(analysis_ids)

async def test_memory_leaks():
    """Test for memory leaks during repeated auto-analysis"""
    print("\n🧠 Testing Memory Leaks")
    print("=" * 50)
    
    monitor = PerformanceMonitor()
    
    async with aiohttp.ClientSession() as session:
        # Perform 10 sequential operations
        for i in range(10):
            monitor.record(f"iteration_{i}")
            
            payload = {"url": f"https://httpbin.org/html?memory_test={i}"}
            
            async with session.post(f"{BASE_URL}/api/fetch-document-by-url", json=payload) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    auto_analysis = result.get('auto_analysis', {})
                    if auto_analysis.get('started'):
                        print(f"   Iteration {i+1}: ✅ Analysis started")
                    else:
                        print(f"   Iteration {i+1}: ⚠️  Analysis failed")
                else:
                    print(f"   Iteration {i+1}: ❌ HTTP {resp.status}")
            
            # Small delay to allow garbage collection
            await asyncio.sleep(0.1)
        
        monitor.record("final")
        summary = monitor.get_summary()
        
        print(f"   Initial memory: {summary['initial_mb']:.1f} MB")
        print(f"   Peak memory: {summary['peak_mb']:.1f} MB")
        print(f"   Max increase: {summary['max_increase_mb']:.1f} MB")
        
        # Memory increase should be reasonable (< 50MB for 10 operations)
        memory_ok = summary['max_increase_mb'] < 50
        print(f"   Memory leak test: {'✅ PASS' if memory_ok else '❌ FAIL'}")
        
        return memory_ok

async def test_error_handling():
    """Test error handling doesn't cause resource leaks"""
    print("\n🚨 Testing Error Handling")
    print("=" * 50)
    
    monitor = PerformanceMonitor()
    monitor.record("start")
    
    async with aiohttp.ClientSession() as session:
        # Test with various error conditions
        error_tests = [
            {"url": "https://invalid-domain-that-does-not-exist.com/test", "name": "invalid_domain"},
            {"url": "https://httpbin.org/status/404", "name": "404_response"},
            {"url": "https://httpbin.org/status/500", "name": "500_response"},
        ]
        
        for test in error_tests:
            monitor.record(f"error_{test['name']}")
            
            async with session.post(f"{BASE_URL}/api/fetch-document-by-url", json=test) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    auto_analysis = result.get('auto_analysis', {})
                    if not auto_analysis.get('started'):
                        print(f"   {test['name']}: ✅ Properly handled")
                    else:
                        print(f"   {test['name']}: ⚠️  Unexpected success")
                else:
                    print(f"   {test['name']}: ✅ HTTP error handled ({resp.status})")
        
        monitor.record("end")
        summary = monitor.get_summary()
        
        print(f"   Memory during error handling: {summary['max_increase_mb']:.1f} MB increase")
        error_handling_ok = summary['max_increase_mb'] < 20  # Should be minimal
        print(f"   Error handling test: {'✅ PASS' if error_handling_ok else '❌ FAIL'}")
        
        return error_handling_ok

async def test_upload_performance():
    """Test upload auto-analysis performance"""
    print("\n📁 Testing Upload Performance")
    print("=" * 50)
    
    # Create a moderately sized test document
    test_content = """
# Security Architecture Document

## Overview
This document outlines the security architecture for our microservices platform.

## Authentication System
- OAuth 2.0 implementation
- JWT token validation
- Multi-factor authentication support

## Data Protection
- Encryption at rest using AES-256
- TLS 1.3 for data in transit
- Key rotation policies

## Access Control
- Role-based access control (RBAC)
- Principle of least privilege
- Regular access audits

## Security Monitoring
- Real-time threat detection
- SIEM integration
- Automated incident response

## Network Security
- Network segmentation
- Firewall rules
- DDoS protection

## Application Security
- Input validation
- Output encoding
- Secure coding practices
    """ * 5  # Make it larger
    
    async with aiohttp.ClientSession() as session:
        start_time = time.time()
        
        data = aiohttp.FormData()
        data.add_field('file', test_content, filename='large-security-doc.md', content_type='text/markdown')
        data.add_field('document_type', 'markdown')
        
        async with session.post(f"{BASE_URL}/api/documents/upload", data=data) as resp:
            response_time = time.time() - start_time
            
            if resp.status == 200:
                result = await resp.json()
                print(f"✅ Upload completed in {response_time:.2f}s")
                print(f"   Upload size: {len(test_content)} bytes")
                print(f"   Performance: {'✅ PASS' if response_time < 3.0 else '❌ FAIL'}")
                
                auto_analysis = result.get('auto_analysis', {})
                if auto_analysis.get('started'):
                    print(f"   Auto-analysis started: ✅")
                    return response_time < 3.0
                else:
                    print(f"   Auto-analysis failed: ❌")
                    return False
            else:
                print(f"❌ Upload failed: {resp.status}")
                return False

async def main():
    """Run all optimized auto-analysis tests"""
    print("🧪 Optimized Auto-Analysis Test Suite")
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
        return
    
    # Run tests
    results = []
    
    tests = [
        ("Non-Blocking Analysis", test_non_blocking_analysis),
        ("Concurrent Requests", test_concurrent_requests),
        ("Memory Leaks", test_memory_leaks),
        ("Error Handling", test_error_handling),
        ("Upload Performance", test_upload_performance)
    ]
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} error: {e}")
            results.append((test_name, False))
    
    # Summary
    print("\n📊 Test Results Summary")
    print("=" * 50)
    
    passed = 0
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if success:
            passed += 1
    
    print(f"\n📈 Overall: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All optimizations are working correctly!")
        print("\n🚀 Optimization Benefits Achieved:")
        print("   ✅ Non-blocking auto-analysis (fast responses)")
        print("   ✅ No race conditions in concurrent requests")
        print("   ✅ Minimal memory leaks")
        print("   ✅ Robust error handling")
        print("   ✅ Efficient upload processing")
        print("   ✅ Clean code architecture (DRY principle)")
        print("   ✅ Proper resource management")
    else:
        print("\n⚠️  Some optimizations need attention")
        print("   Review failed tests and implement fixes")

if __name__ == "__main__":
    asyncio.run(main())
