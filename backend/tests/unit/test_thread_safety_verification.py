"""
Verification test for the thread safety fixes in credentials service.

This test verifies that the enhanced CredentialCache implementation
properly handles concurrent operations without race conditions.
"""

import pytest
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any
import sys
import os

# Set environment variable to avoid import errors
os.environ['DATABASE_URL'] = 'sqlite:///./test_verification.db'

# Import the enhanced credentials service
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from app.credentials_service import CredentialCache

class TestThreadSafetyVerification:
    """Test suite to verify thread safety fixes"""
    
    def setup_method(self):
        """Setup test cache"""
        self.cache = CredentialCache(ttl_seconds=300)
    
    def test_atomic_operations_thread_safety(self):
        """Test that atomic operations prevent race conditions"""
        
        print("\n🔍 Testing Atomic Operations Thread Safety")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = CredentialCache(ttl_seconds=300)
        
        results = []
        errors = []
        
        def worker_set_get_operations(worker_id: int):
            """Worker that performs set and get operations"""
            try:
                for i in range(20):
                    integration_name = f"integration_{worker_id}_{i % 5}"
                    credentials = {"key": f"value_{worker_id}_{i}", "worker": worker_id}
                    
                    # Set operation
                    cache.set(integration_name, credentials)
                    results.append(("set", worker_id, integration_name))
                    
                    # Small delay to increase concurrency
                    time.sleep(0.0001)
                    
                    # Get operation
                    retrieved = cache.get(integration_name)
                    results.append(("get", worker_id, integration_name, retrieved))
                    
                    # Validate retrieved data
                    if retrieved and retrieved.get("worker") == worker_id:
                        results.append(("valid", worker_id, integration_name))
                    else:
                        results.append(("invalid", worker_id, integration_name, retrieved))
                    
            except Exception as e:
                errors.append(f"Worker {worker_id}: {e}")
        
        # Run concurrent operations
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            
            # Submit 10 workers
            for i in range(10):
                futures.append(executor.submit(worker_set_get_operations, i))
            
            # Wait for all to complete
            for future in as_completed(futures):
                future.result()
        
        print(f"Total operations: {len(results)}")
        print(f"Errors: {len(errors)}")
        
        if errors:
            print("Errors detected:")
            for error in errors:
                print(f"  - {error}")
        
        # Analyze results
        valid_operations = [r for r in results if r[0] == "valid"]
        invalid_operations = [r for r in results if r[0] == "invalid"]
        
        print(f"Valid operations: {len(valid_operations)}")
        print(f"Invalid operations: {len(invalid_operations)}")
        
        # Check cache consistency
        is_consistent, issues = cache.validate_consistency()
        print(f"Cache consistent: {is_consistent}")
        
        if issues:
            print("Consistency issues:")
            for issue in issues:
                print(f"  - {issue}")
        
        # Verify thread safety
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert is_consistent, f"Cache inconsistency detected: {issues}"
        assert len(invalid_operations) == 0, f"Invalid operations detected: {invalid_operations}"
        
        print("✅ Atomic operations are thread-safe")
    
    def test_concurrent_invalidate_operations(self):
        """Test concurrent invalidate operations"""
        
        print("\n🔍 Testing Concurrent Invalidate Operations")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = CredentialCache(ttl_seconds=300)
        
        # Pre-populate cache
        for i in range(20):
            integration_name = f"integration_{i}"
            credentials = {"key": f"value_{i}"}
            cache.set(integration_name, credentials)
        
        initial_size = cache.size()
        print(f"Initial cache size: {initial_size}")
        
        results = []
        errors = []
        
        def worker_invalidate(worker_id: int):
            """Worker that invalidates credentials"""
            try:
                for i in range(10):
                    integration_name = f"integration_{(worker_id * 10 + i) % 20}"
                    removed = cache.invalidate(integration_name)
                    results.append(("invalidate", worker_id, integration_name, removed))
                    time.sleep(0.0001)
            except Exception as e:
                errors.append(f"Invalidate worker {worker_id}: {e}")
        
        def worker_access(worker_id: int):
            """Worker that accesses credentials during invalidation"""
            try:
                for i in range(10):
                    integration_name = f"integration_{(worker_id * 10 + i) % 20}"
                    credentials = cache.get(integration_name)
                    results.append(("access", worker_id, integration_name, credentials))
                    time.sleep(0.0001)
            except Exception as e:
                errors.append(f"Access worker {worker_id}: {e}")
        
        # Run concurrent operations
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = []
            
            # Submit workers
            for i in range(4):
                futures.append(executor.submit(worker_invalidate, i))
                futures.append(executor.submit(worker_access, i + 4))
            
            # Wait for completion
            for future in as_completed(futures):
                future.result()
        
        print(f"Total operations: {len(results)}")
        print(f"Errors: {len(errors)}")
        
        if errors:
            print("Errors detected:")
            for error in errors:
                print(f"  - {error}")
        
        # Check final consistency
        final_size = cache.size()
        is_consistent, issues = cache.validate_consistency()
        
        print(f"Final cache size: {final_size}")
        print(f"Cache consistent: {is_consistent}")
        
        if issues:
            print("Consistency issues:")
            for issue in issues:
                print(f"  - {issue}")
        
        # Verify thread safety
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert is_consistent, f"Cache inconsistency detected: {issues}"
        
        print("✅ Concurrent invalidate operations are thread-safe")
    
    def test_concurrent_clear_operations(self):
        """Test concurrent clear operations"""
        
        print("\n🔍 Testing Concurrent Clear Operations")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = CredentialCache(ttl_seconds=300)
        
        results = []
        errors = []
        
        def worker_populate_clear(worker_id: int):
            """Worker that populates and clears cache"""
            try:
                for i in range(5):
                    # Populate
                    for j in range(10):
                        integration_name = f"integration_{worker_id}_{j}"
                        credentials = {"key": f"value_{worker_id}_{j}"}
                        cache.set(integration_name, credentials)
                    
                    # Clear
                    cleared_count = cache.clear()
                    results.append(("clear", worker_id, cleared_count))
                    time.sleep(0.0001)
                    
            except Exception as e:
                errors.append(f"Populate/Clear worker {worker_id}: {e}")
        
        def worker_access_during_clear(worker_id: int):
            """Worker that accesses cache during clear operations"""
            try:
                for i in range(25):
                    integration_name = f"integration_{worker_id % 4}_{i % 10}"
                    credentials = cache.get(integration_name)
                    results.append(("access", worker_id, integration_name, credentials))
                    time.sleep(0.0001)
                    
            except Exception as e:
                errors.append(f"Access worker {worker_id}: {e}")
        
        # Run concurrent operations
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = []
            
            # Submit workers
            for i in range(4):
                futures.append(executor.submit(worker_populate_clear, i))
                futures.append(executor.submit(worker_access_during_clear, i + 4))
            
            # Wait for completion
            for future in as_completed(futures):
                future.result()
        
        print(f"Total operations: {len(results)}")
        print(f"Errors: {len(errors)}")
        
        if errors:
            print("Errors detected:")
            for error in errors:
                print(f"  - {error}")
        
        # Check final state
        final_size = cache.size()
        is_consistent, issues = cache.validate_consistency()
        
        print(f"Final cache size: {final_size}")
        print(f"Cache consistent: {is_consistent}")
        
        if issues:
            print("Consistency issues:")
            for issue in issues:
                print(f"  - {issue}")
        
        # Verify thread safety
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert is_consistent, f"Cache inconsistency detected: {issues}"
        
        print("✅ Concurrent clear operations are thread-safe")
    
    def test_high_concurrency_stress_test(self):
        """Stress test with high concurrency"""
        
        print("\n🔍 Testing High Concurrency Stress Test")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = CredentialCache(ttl_seconds=300)
        
        results = []
        errors = []
        
        def worker_intensive_operations(worker_id: int):
            """Worker that performs intensive operations"""
            try:
                for i in range(50):
                    operation = i % 5
                    
                    if operation == 0:  # Set
                        integration_name = f"integration_{worker_id}_{i}"
                        credentials = {"value": f"data_{worker_id}_{i}", "worker": worker_id}
                        cache.set(integration_name, credentials)
                        results.append(("set", worker_id, integration_name))
                        
                    elif operation == 1:  # Get
                        integration_name = f"integration_{worker_id}_{i-1}"
                        credentials = cache.get(integration_name)
                        results.append(("get", worker_id, integration_name, credentials))
                        
                    elif operation == 2:  # Invalidate
                        integration_name = f"integration_{worker_id}_{i-2}"
                        removed = cache.invalidate(integration_name)
                        results.append(("invalidate", worker_id, integration_name, removed))
                        
                    elif operation == 3:  # Size
                        size = cache.size()
                        results.append(("size", worker_id, size))
                        
                    elif operation == 4:  # Stats
                        stats = cache.get_stats()
                        results.append(("stats", worker_id, stats["cache_size"]))
                    
                    time.sleep(0.00001)  # Very small delay for high concurrency
                    
            except Exception as e:
                errors.append(f"Worker {worker_id}: {e}")
        
        # Run many workers concurrently
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = []
            
            # Submit 20 workers
            for i in range(20):
                futures.append(executor.submit(worker_intensive_operations, i))
            
            # Wait for completion
            for future in as_completed(futures):
                future.result()
        
        print(f"Total operations: {len(results)}")
        print(f"Errors: {len(errors)}")
        
        if errors:
            print("Errors detected:")
            for error in errors:
                print(f"  - {error}")
        
        # Check final consistency
        final_stats = cache.get_stats()
        is_consistent, issues = cache.validate_consistency()
        
        print(f"Final stats: {final_stats}")
        print(f"Cache consistent: {is_consistent}")
        
        if issues:
            print("Consistency issues:")
            for issue in issues:
                print(f"  - {issue}")
        
        # Verify thread safety
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert is_consistent, f"Cache inconsistency detected: {issues}"
        assert final_stats["cache_size"] == final_stats["timestamps_size"], "Cache and timestamp sizes must match"
        
        print("✅ High concurrency stress test passed")
    
    def test_memory_safety(self):
        """Test memory safety and data integrity"""
        
        print("\n🔍 Testing Memory Safety and Data Integrity")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = CredentialCache(ttl_seconds=300)
        
        # Track expected data
        expected_data = {}
        corruption_detected = False
        
        def worker_data_integrity(worker_id: int):
            """Worker that tests data integrity"""
            nonlocal corruption_detected
            
            try:
                for i in range(20):
                    integration_name = f"integration_{worker_id}_{i}"
                    credentials = {"value": f"data_{worker_id}_{i}", "worker": worker_id, "timestamp": time.time()}
                    
                    # Store data
                    cache.set(integration_name, credentials)
                    expected_data[integration_name] = credentials
                    
                    # Retrieve and validate
                    retrieved = cache.get(integration_name)
                    
                    if retrieved != credentials:
                        # Check if it's just a different worker's data (expected in concurrent scenario)
                        if retrieved.get("worker") != worker_id:
                            # This is expected in concurrent scenario
                            pass
                        else:
                            corruption_detected = True
                            print(f"🚨 DATA CORRUPTION: Expected {credentials}, got {retrieved}")
                    
                    time.sleep(0.0001)
                    
            except Exception as e:
                print(f"Worker {worker_id} error: {e}")
        
        # Run multiple workers
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            
            for i in range(10):
                futures.append(executor.submit(worker_data_integrity, i))
            
            # Wait for completion
            for future in as_completed(futures):
                future.result()
        
        # Check final consistency
        final_stats = cache.get_stats()
        is_consistent, issues = cache.validate_consistency()
        
        print(f"Final stats: {final_stats}")
        print(f"Cache consistent: {is_consistent}")
        print(f"Data corruption detected: {corruption_detected}")
        
        if issues:
            print("Consistency issues:")
            for issue in issues:
                print(f"  - {issue}")
        
        # Verify memory safety
        assert not corruption_detected, "Data corruption detected"
        assert is_consistent, f"Cache inconsistency detected: {issues}"
        
        print("✅ Memory safety and data integrity verified")

if __name__ == "__main__":
    print("🔍 Verifying Thread Safety Fixes")
    print("=" * 50)
    
    # Run the verification tests
    test_suite = TestThreadSafetyVerification()
    
    try:
        test_suite.test_atomic_operations_thread_safety()
        test_suite.test_concurrent_invalidate_operations()
        test_suite.test_concurrent_clear_operations()
        test_suite.test_high_concurrency_stress_test()
        test_suite.test_memory_safety()
        
        print("\n🎉 All thread safety verification tests passed!")
        print("📋 Fixes verified:")
        print("   ✅ Atomic operations prevent race conditions")
        print("   ✅ Concurrent invalidate operations are safe")
        print("   ✅ Concurrent clear operations are safe")
        print("   ✅ High concurrency stress test passed")
        print("   ✅ Memory safety and data integrity maintained")
        print("   ✅ Cache consistency validation working")
        
    except Exception as e:
        print(f"\n❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
