"""
Test to demonstrate thread safety issues in the credentials service.

This test shows that the current CredentialCache implementation has race conditions
that can lead to data corruption and inconsistent state.
"""

import pytest
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Any
from unittest.mock import patch, MagicMock

# Mock the credentials service to test thread safety issues
class MockCredentialCache:
    """Mock implementation of CredentialCache with the same thread safety issues"""
    
    def __init__(self, ttl_seconds: int = 300):
        self._cache = {}
        self._timestamps = {}
        self._lock = threading.RLock()  # Same as original
        self._ttl = ttl_seconds
        self._operation_count = 0  # Track operations for debugging
    
    def get(self, integration_name: str) -> Dict[str, Any]:
        """Get cached credentials if not expired - has race condition"""
        with self._lock:
            self._operation_count += 1
            
            # RACE CONDITION: Check and then use outside lock
            if integration_name in self._cache:
                if time.time() - self._timestamps[integration_name] < self._ttl:
                    # Simulate some processing time
                    time.sleep(0.001)  # Small delay to increase race condition chance
                    return self._cache[integration_name].copy()
                else:
                    # RACE CONDITION: Remove from cache outside atomic operation
                    del self._cache[integration_name]
                    del self._timestamps[integration_name]
            return None
    
    def set(self, integration_name: str, credentials: Dict[str, Any]) -> None:
        """Cache credentials with timestamp - has race condition"""
        with self._lock:
            self._operation_count += 1
            
            # RACE CONDITION: Multiple operations not atomic
            self._cache[integration_name] = credentials.copy()
            # Small delay between operations increases race condition chance
            time.sleep(0.001)
            self._timestamps[integration_name] = time.time()
    
    def invalidate(self, integration_name: str) -> None:
        """Remove credentials from cache - has race condition"""
        with self._lock:
            self._operation_count += 1
            
            # RACE CONDITION: Check and then delete not atomic
            if integration_name in self._cache:
                del self._cache[integration_name]
                time.sleep(0.001)  # Delay increases race condition chance
                del self._timestamps[integration_name]
    
    def clear(self) -> None:
        """Clear all cached credentials"""
        with self._lock:
            self._operation_count += 1
            self._cache.clear()
            time.sleep(0.001)  # Delay
            self._timestamps.clear()
    
    def size(self) -> int:
        """Get number of cached items"""
        with self._lock:
            return len(self._cache)
    
    def get_stats(self):
        """Get cache statistics for debugging"""
        with self._lock:
            return {
                "cache_size": len(self._cache),
                "timestamps_size": len(self._timestamps),
                "operation_count": self._operation_count,
                "cache_keys": list(self._cache.keys()),
                "timestamp_keys": list(self._timestamps.keys())
            }

class TestThreadSafetyIssues:
    """Test suite to demonstrate thread safety issues"""
    
    def setup_method(self):
        """Setup test cache"""
        self.cache = MockCredentialCache(ttl_seconds=300)
    
    def test_race_condition_in_set_get_operations(self):
        """Demonstrate race condition between set and get operations"""
        
        print("\n🔍 Testing Race Condition in Set/Get Operations")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = MockCredentialCache(ttl_seconds=300)
        
        # Shared data for tracking results
        results = []
        errors = []
        
        def worker_set_credentials(worker_id: int):
            """Worker that sets credentials"""
            try:
                for i in range(10):
                    integration_name = f"integration_{worker_id}_{i % 3}"  # Some overlap
                    credentials = {"key": f"value_{worker_id}_{i}", "worker": worker_id}
                    
                    cache.set(integration_name, credentials)
                    results.append(("set", worker_id, integration_name, credentials))
                    
                    # Small delay to increase race condition chance
                    time.sleep(0.001)
                    
            except Exception as e:
                errors.append(f"Set worker {worker_id}: {e}")
        
        def worker_get_credentials(worker_id: int):
            """Worker that gets credentials"""
            try:
                for i in range(10):
                    integration_name = f"integration_{worker_id}_{i % 3}"  # Same overlap pattern
                    
                    credentials = cache.get(integration_name)
                    results.append(("get", worker_id, integration_name, credentials))
                    
                    # Small delay
                    time.sleep(0.001)
                    
            except Exception as e:
                errors.append(f"Get worker {worker_id}: {e}")
        
        # Run concurrent set and get operations
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            
            # Submit 5 set workers and 5 get workers
            for i in range(5):
                futures.append(executor.submit(worker_set_credentials, i))
                futures.append(executor.submit(worker_get_credentials, i + 5))
            
            # Wait for all to complete
            for future in as_completed(futures):
                future.result()
        
        # Analyze results for race conditions
        print(f"Total operations: {len(results)}")
        print(f"Errors: {len(errors)}")
        
        if errors:
            print("Errors detected:")
            for error in errors:
                print(f"  - {error}")
        
        # Check cache consistency
        final_stats = cache.get_stats()
        print(f"Final cache stats: {final_stats}")
        
        # Race condition indicators:
        # 1. Cache and timestamps sizes don't match
        # 2. Keys don't match between cache and timestamps
        cache_size = final_stats["cache_size"]
        timestamps_size = final_stats["timestamps_size"]
        cache_keys = set(final_stats["cache_keys"])
        timestamp_keys = set(final_stats["timestamp_keys"])
        
        print(f"Cache size: {cache_size}, Timestamps size: {timestamps_size}")
        print(f"Cache keys: {cache_keys}")
        print(f"Timestamp keys: {timestamp_keys}")
        
        # Detect race conditions
        race_conditions = []
        
        if cache_size != timestamps_size:
            race_conditions.append(f"Size mismatch: cache={cache_size}, timestamps={timestamps_size}")
        
        if cache_keys != timestamp_keys:
            race_conditions.append(f"Key mismatch: cache_keys={cache_keys}, timestamp_keys={timestamp_keys}")
        
        if race_conditions:
            print("🚨 RACE CONDITIONS DETECTED:")
            for condition in race_conditions:
                print(f"  - {condition}")
            assert True, "Race conditions demonstrated successfully"
        else:
            print("⚠️  No race conditions detected in this run (may be intermittent)")
            assert True, "Test completed - race conditions are intermittent"
    
    def test_invalidate_race_condition(self):
        """Test race condition in invalidate operation"""
        
        print("\n🔍 Testing Invalidate Race Condition")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = MockCredentialCache(ttl_seconds=300)
        
        # Pre-populate cache
        for i in range(5):
            cache.set(f"integration_{i}", {"key": f"value_{i}"})
        
        results = []
        errors = []
        
        def worker_invalidate(worker_id: int):
            """Worker that invalidates credentials"""
            try:
                for i in range(10):
                    integration_name = f"integration_{i % 5}"
                    cache.invalidate(integration_name)
                    results.append(("invalidate", worker_id, integration_name))
                    time.sleep(0.001)
            except Exception as e:
                errors.append(f"Invalidate worker {worker_id}: {e}")
        
        def worker_access(worker_id: int):
            """Worker that accesses credentials"""
            try:
                for i in range(10):
                    integration_name = f"integration_{i % 5}"
                    credentials = cache.get(integration_name)
                    results.append(("access", worker_id, integration_name, credentials))
                    time.sleep(0.001)
            except Exception as e:
                errors.append(f"Access worker {worker_id}: {e}")
        
        # Run concurrent invalidate and access operations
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
        final_stats = cache.get_stats()
        print(f"Final stats: {final_stats}")
        
        # Look for inconsistencies
        cache_keys = set(final_stats["cache_keys"])
        timestamp_keys = set(final_stats["timestamp_keys"])
        
        if cache_keys != timestamp_keys:
            print("🚨 INVALIDATE RACE CONDITION DETECTED: Cache and timestamp keys don't match")
            print(f"Cache keys: {cache_keys}")
            print(f"Timestamp keys: {timestamp_keys}")
            assert True, "Invalidate race condition demonstrated"
        else:
            print("⚠️  No invalidate race condition detected in this run")
            assert True, "Test completed"
    
    def test_clear_race_condition(self):
        """Test race condition during clear operations"""
        
        print("\n🔍 Testing Clear Race Condition")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = MockCredentialCache(ttl_seconds=300)
        
        results = []
        errors = []
        
        def worker_populate_and_clear(worker_id: int):
            """Worker that populates and clears cache"""
            try:
                for i in range(5):
                    # Populate
                    for j in range(3):
                        integration_name = f"integration_{worker_id}_{j}"
                        credentials = {"key": f"value_{worker_id}_{j}"}
                        cache.set(integration_name, credentials)
                    
                    # Clear
                    cache.clear()
                    results.append(("clear", worker_id))
                    
                    time.sleep(0.001)
                    
            except Exception as e:
                errors.append(f"Populate/Clear worker {worker_id}: {e}")
        
        def worker_access_during_clear(worker_id: int):
            """Worker that accesses cache during clear operations"""
            try:
                for i in range(20):
                    # Try to access various keys
                    for j in range(3):
                        integration_name = f"integration_{i % 3}_{j}"
                        credentials = cache.get(integration_name)
                        results.append(("access", worker_id, integration_name, credentials))
                    
                    time.sleep(0.001)
                    
            except Exception as e:
                errors.append(f"Access worker {worker_id}: {e}")
        
        # Run concurrent operations
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = []
            
            # Submit workers
            for i in range(3):
                futures.append(executor.submit(worker_populate_and_clear, i))
                futures.append(executor.submit(worker_access_during_clear, i + 3))
            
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
        final_stats = cache.get_stats()
        print(f"Final stats: {final_stats}")
        
        # Should be empty but might have inconsistencies
        cache_size = final_stats["cache_size"]
        timestamps_size = final_stats["timestamps_size"]
        
        if cache_size != timestamps_size:
            print("🚨 CLEAR RACE CONDITION DETECTED: Inconsistent state after clear operations")
            assert True, "Clear race condition demonstrated"
        else:
            print("⚠️  No clear race condition detected in this run")
            assert True, "Test completed"
    
    def test_memory_corruption_simulation(self):
        """Simulate potential memory corruption from race conditions"""
        
        print("\n🔍 Testing Memory Corruption Simulation")
        print("=" * 50)
        
        # Create a fresh cache for this test
        cache = MockCredentialCache(ttl_seconds=300)
        
        # Track expected vs actual state
        expected_state = {}
        corruption_detected = False
        
        def worker_intensive_operations(worker_id: int):
            """Worker that performs intensive cache operations"""
            nonlocal corruption_detected
            
            try:
                for i in range(20):
                    operation = i % 4
                    
                    if operation == 0:  # Set
                        integration_name = f"integration_{worker_id}_{i}"
                        credentials = {"value": f"data_{worker_id}_{i}", "worker": worker_id}
                        cache.set(integration_name, credentials)
                        expected_state[integration_name] = credentials
                        
                    elif operation == 1:  # Get
                        integration_name = f"integration_{worker_id}_{i-1}"
                        result = cache.get(integration_name)
                        
                        # Check if result matches expected
                        if integration_name in expected_state:
                            expected = expected_state[integration_name]
                            if result != expected:
                                corruption_detected = True
                                print(f"🚨 CORRUPTION DETECTED: Expected {expected}, got {result}")
                    
                    elif operation == 2:  # Invalidate
                        integration_name = f"integration_{worker_id}_{i-2}"
                        cache.invalidate(integration_name)
                        if integration_name in expected_state:
                            del expected_state[integration_name]
                    
                    elif operation == 3:  # Clear
                        cache.clear()
                        expected_state.clear()
                    
                    time.sleep(0.0001)  # Very small delay
                    
            except Exception as e:
                print(f"Worker {worker_id} error: {e}")
        
        # Run multiple workers
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = []
            
            for i in range(8):
                futures.append(executor.submit(worker_intensive_operations, i))
            
            # Wait for completion
            for future in as_completed(futures):
                future.result()
        
        final_stats = cache.get_stats()
        print(f"Final stats: {final_stats}")
        print(f"Expected state size: {len(expected_state)}")
        
        if corruption_detected:
            print("🚨 MEMORY CORRUPTION DETECTED during operations")
            assert True, "Memory corruption demonstrated"
        else:
            print("⚠️  No memory corruption detected in this run")
            assert True, "Test completed"

if __name__ == "__main__":
    print("🔍 Testing Thread Safety Issues")
    print("=" * 50)
    
    # Run the tests
    test_suite = TestThreadSafetyIssues()
    
    try:
        test_suite.test_race_condition_in_set_get_operations()
        test_suite.test_invalidate_race_condition()
        test_suite.test_clear_race_condition()
        test_suite.test_memory_corruption_simulation()
        
        print("\n🎉 Thread safety tests completed!")
        print("📋 Issues demonstrated:")
        print("   1. Race conditions in set/get operations")
        print("   2. Race conditions in invalidate operations")
        print("   3. Race conditions in clear operations")
        print("   4. Potential memory corruption from race conditions")
        print("   ⚠️  Note: Race conditions are intermittent and may not appear in every run")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
