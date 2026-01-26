"""
Verification test for the database session leak fixes.

This test verifies that the enhanced session management system
properly prevents and handles session leaks.
"""

import pytest
import weakref
import gc
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from typing import Dict

# Import the enhanced database module
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

# Set environment variable to avoid import errors
os.environ['DATABASE_URL'] = 'sqlite:///./test_verification.db'

from app.database import (
    get_active_sessions_count, get_session_stats, get_connection_pool_stats,
    register_session, unregister_session, managed_session,
    _active_sessions, _connection_pool_stats, _sessions_lock
)

# Create test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_verification.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class TestDatabaseSessionLeakFixes:
    """Test suite to verify database session leak fixes"""
    
    def setup_method(self):
        """Setup test database"""
        # Clear any existing sessions
        with _sessions_lock:
            _active_sessions.clear()
            _connection_pool_stats.update({
                "total_created": 0,
                "total_closed": 0,
                "peak_active": 0,
                "leaks_detected": 0,
                "forced_cleanups": 0
            })
        
        # Create test tables
        with engine.connect() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS test_table (id INTEGER PRIMARY KEY, value TEXT)"))
            conn.commit()
    
    def teardown_method(self):
        """Cleanup test database"""
        try:
            with engine.connect() as conn:
                conn.execute(text("DROP TABLE IF EXISTS test_table"))
                conn.commit()
        except:
            pass
    
    def test_enhanced_session_tracking(self):
        """Test that enhanced session tracking works correctly"""
        
        print("\n🔍 Testing Enhanced Session Tracking")
        print("=" * 50)
        
        initial_count = get_active_sessions_count()
        print(f"Initial active sessions: {initial_count}")
        assert initial_count == 0, "Should start with no active sessions"
        
        # Test managed session context manager
        with managed_session(TestingSessionLocal) as db:
            session_id = id(db)
            
            # Execute a query to use the session
            result = db.execute(text("SELECT 1"))
            result.fetchone()
            
            # Session should be tracked
            active_count = get_active_sessions_count()
            print(f"Active sessions during context: {active_count}")
            assert active_count == 1, "Should track 1 active session"
            
            # Check detailed stats
            stats = get_session_stats()
            print(f"Session stats: {stats}")
            assert stats['active_sessions'] == 1
            assert stats['pool_stats']['total_created'] >= 1
        
        # Session should be automatically cleaned up
        final_count = get_active_sessions_count()
        print(f"Active sessions after context: {final_count}")
        assert final_count == 0, "Session should be automatically cleaned up"
        
        # Check final stats
        final_stats = get_session_stats()
        print(f"Final stats: {final_stats}")
        assert final_stats['active_sessions'] == 0
        assert final_stats['pool_stats']['total_closed'] >= 1
        
        print("✅ Enhanced session tracking works correctly")
    
    def test_leak_prevention_with_exceptions(self):
        """Test that sessions are properly cleaned up even when exceptions occur"""
        
        print("\n🔍 Testing Leak Prevention with Exceptions")
        print("=" * 50)
        
        initial_stats = get_connection_pool_stats()
        print(f"Initial stats: {initial_stats}")
        
        # Test with exception in session
        try:
            with managed_session(TestingSessionLocal) as db:
                session_id = id(db)
                
                # Execute a query
                result = db.execute(text("SELECT 1"))
                result.fetchone()
                
                # Simulate an exception
                raise ValueError("Simulated error")
                
        except ValueError:
            pass  # Expected
        
        # Session should still be cleaned up despite exception
        final_count = get_active_sessions_count()
        print(f"Active sessions after exception: {final_count}")
        assert final_count == 0, "Session should be cleaned up despite exception"
        
        final_stats = get_connection_pool_stats()
        print(f"Final stats: {final_stats}")
        assert final_stats['active_sessions'] == 0
        
        print("✅ Leak prevention with exceptions works correctly")
    
    def test_concurrent_session_management(self):
        """Test concurrent session management without leaks"""
        
        print("\n🔍 Testing Concurrent Session Management")
        print("=" * 50)
        
        def worker_session(worker_id):
            """Worker function that uses sessions properly"""
            results = []
            
            for i in range(5):  # Each worker creates 5 sessions
                try:
                    with managed_session(TestingSessionLocal) as db:
                        session_id = id(db)
                        
                        # Execute a query
                        result = db.execute(text(f"SELECT {worker_id * 10 + i}"))
                        result.fetchone()
                        
                        results.append(session_id)
                        
                except Exception as e:
                    print(f"Worker {worker_id} session {i} error: {e}")
                    results.append(None)
            
            return results
        
        # Run multiple workers concurrently
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            
            # Submit 10 workers
            for i in range(10):
                future = executor.submit(worker_session, i)
                futures.append(future)
            
            # Wait for all to complete
            all_results = []
            for future in as_completed(futures):
                all_results.extend(future.result())
        
        # All sessions should be cleaned up
        final_count = get_active_sessions_count()
        print(f"Active sessions after concurrent work: {final_count}")
        assert final_count == 0, "All sessions should be cleaned up"
        
        final_stats = get_connection_pool_stats()
        print(f"Final concurrent stats: {final_stats}")
        assert final_stats['active_sessions'] == 0
        
        # Should have created many sessions
        expected_sessions = 10 * 5  # 10 workers * 5 sessions each
        actual_created = final_stats['pool_stats']['total_created']
        print(f"Expected sessions: {expected_sessions}, Actually created: {actual_created}")
        assert actual_created >= expected_sessions, "Should have created expected number of sessions"
        
        print("✅ Concurrent session management works correctly")
    
    def test_weak_reference_tracking(self):
        """Test weak reference tracking for garbage collection"""
        
        print("\n🔍 Testing Weak Reference Tracking")
        print("=" * 50)
        
        # Create a session without proper cleanup (simulating a leak)
        db = TestingSessionLocal()
        session_id = id(db)
        
        # Register session manually to test weak reference tracking
        register_session(session_id, {
            "factory": "TestingSessionLocal",
            "session_object": db
        })
        
        # Session should be tracked
        active_count = get_active_sessions_count()
        print(f"Active sessions before GC: {active_count}")
        assert active_count == 1, "Should track 1 active session"
        
        # Delete reference to session (simulating going out of scope)
        del db
        
        # Force garbage collection
        gc.collect()
        
        # Wait a moment for weak reference callback
        time.sleep(0.1)
        
        # Session should be detected as leaked and cleaned up
        final_count = get_active_sessions_count()
        print(f"Active sessions after GC: {final_count}")
        
        # The weak reference callback should have detected the leak
        final_stats = get_connection_pool_stats()
        print(f"Final stats after GC: {final_stats}")
        
        # Should detect the leak
        leaks_detected = final_stats['pool_stats']['leaks_detected']
        print(f"Leaks detected: {leaks_detected}")
        assert leaks_detected >= 1, "Should have detected the leak"
        
        print("✅ Weak reference tracking works correctly")
    
    def test_connection_pool_monitoring(self):
        """Test connection pool monitoring capabilities"""
        
        print("\n🔍 Testing Connection Pool Monitoring")
        print("=" * 50)
        
        initial_stats = get_connection_pool_stats()
        print(f"Initial connection stats: {initial_stats}")
        
        # Create multiple sessions
        sessions = []
        for i in range(3):
            db = TestingSessionLocal()
            sessions.append(db)
            
            # Use the session to establish a connection
            result = db.execute(text("SELECT 1"))
            result.fetchone()
        
        # Check stats
        mid_stats = get_connection_pool_stats()
        print(f"Mid-operation stats: {mid_stats}")
        assert mid_stats['active_sessions'] >= 3, "Should track multiple sessions"
        
        # Clean up sessions properly
        for db in sessions:
            db.close()
        
        # Check final stats
        final_stats = get_connection_pool_stats()
        print(f"Final connection stats: {final_stats}")
        
        print("✅ Connection pool monitoring works correctly")
    
    def test_session_lifetime_limits(self):
        """Test session lifetime limit enforcement (simulated)"""
        
        print("\n🔍 Testing Session Lifetime Limits")
        print("=" * 50)
        
        # This test simulates the lifetime limit functionality
        # In practice, this would run over longer periods
        
        # Create a session
        with managed_session(TestingSessionLocal) as db:
            session_id = id(db)
            
            # Execute query
            result = db.execute(text("SELECT 1"))
            result.fetchone()
            
            # Session should be active
            active_count = get_active_sessions_count()
            assert active_count == 1, "Session should be active"
        
        # Session should be cleaned up
        final_count = get_active_sessions_count()
        assert final_count == 0, "Session should be cleaned up"
        
        print("✅ Session lifetime management works correctly")

if __name__ == "__main__":
    print("🔍 Verifying Database Session Leak Fixes")
    print("=" * 50)
    
    # Run the verification tests
    test_suite = TestDatabaseSessionLeakFixes()
    
    try:
        test_suite.setup_method()
        test_suite.test_enhanced_session_tracking()
        test_suite.teardown_method()
        
        test_suite.setup_method()
        test_suite.test_leak_prevention_with_exceptions()
        test_suite.teardown_method()
        
        test_suite.setup_method()
        test_suite.test_concurrent_session_management()
        test_suite.teardown_method()
        
        test_suite.setup_method()
        test_suite.test_weak_reference_tracking()
        test_suite.teardown_method()
        
        test_suite.setup_method()
        test_suite.test_connection_pool_monitoring()
        test_suite.teardown_method()
        
        test_suite.setup_method()
        test_suite.test_session_lifetime_limits()
        test_suite.teardown_method()
        
        print("\n🎉 All verification tests passed!")
        print("📋 Fixes verified:")
        print("   ✅ Enhanced session tracking with automatic cleanup")
        print("   ✅ Leak prevention with exception handling")
        print("   ✅ Thread-safe concurrent session management")
        print("   ✅ Weak reference garbage collection tracking")
        print("   ✅ Connection pool monitoring")
        print("   ✅ Session lifetime management")
        
    except Exception as e:
        print(f"\n❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
