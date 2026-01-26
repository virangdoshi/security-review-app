"""
Test to verify database session leak fixes are working correctly.

This test ensures that the new session management system properly
tracks and cleans up database sessions.
"""

import pytest
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import (
    Base, get_db, managed_session, register_session, unregister_session,
    get_session_stats, get_active_sessions_count, SessionLocal
)

# Create test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_db_fix.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class TestDatabaseSessionFix:
    """Test suite to verify database session leak fixes"""
    
    @pytest.fixture(autouse=True)
    def setup_database(self):
        """Setup test database"""
        Base.metadata.create_all(bind=engine)
        yield
        Base.metadata.drop_all(bind=engine)
    
    def test_managed_session_proper_cleanup(self):
        """Test that managed sessions are properly cleaned up"""
        
        initial_count = get_active_sessions_count()
        assert initial_count == 0, "Should start with no active sessions"
        
        # Use managed session context manager
        with managed_session(TestingSessionLocal) as db:
            session_id = id(db)
            
            # Session should be registered
            active_count = get_active_sessions_count()
            assert active_count == 1, f"Should have 1 active session, got {active_count}"
            
            # Execute a query to ensure session is used
            result = db.execute("SELECT 1")
            result.fetchone()
            
            # Session should still be active
            assert get_active_sessions_count() == 1
        
        # After context manager exits, session should be cleaned up
        final_count = get_active_sessions_count()
        assert final_count == 0, f"Should have 0 active sessions after cleanup, got {final_count}"
        
        print("✅ SUCCESS: Managed session properly cleaned up")
    
    def test_exception_handling_in_managed_session(self):
        """Test that exceptions don't prevent session cleanup"""
        
        initial_count = get_active_sessions_count()
        
        try:
            with managed_session(TestingSessionLocal) as db:
                session_id = id(db)
                
                # Session should be registered
                assert get_active_sessions_count() == 1
                
                # Simulate an error
                db.execute("SELECT * FROM non_existent_table")
                db.commit()
                
        except Exception as e:
            # Expected to fail
            assert "no such table" in str(e).lower()
        
        # Session should still be cleaned up despite exception
        final_count = get_active_sessions_count()
        assert final_count == 0, f"Session should be cleaned up after exception, got {final_count}"
        
        print("✅ SUCCESS: Session cleanup works with exceptions")
    
    def test_concurrent_session_management(self):
        """Test session management under concurrent load"""
        
        initial_count = get_active_sessions_count()
        initial_stats = get_session_stats()
        
        def worker_task(worker_id):
            """Worker task that uses database sessions"""
            results = []
            
            for i in range(3):
                try:
                    with managed_session(TestingSessionLocal) as db:
                        session_id = id(db)
                        
                        # Execute a simple query
                        result = db.execute("SELECT ? + ?", (worker_id, i))
                        sum_result = result.fetchone()[0]
                        
                        results.append({
                            "worker_id": worker_id,
                            "iteration": i,
                            "sum": sum_result,
                            "session_id": session_id
                        })
                        
                        # Small delay to simulate work
                        time.sleep(0.01)
                        
                except Exception as e:
                    results.append({
                        "worker_id": worker_id,
                        "error": str(e)
                    })
            
            return results
        
        # Run multiple workers concurrently
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures = []
            
            # Submit 10 workers
            for worker_id in range(10):
                future = executor.submit(worker_task, worker_id)
                futures.append(future)
            
            # Collect results
            all_results = []
            for future in as_completed(futures):
                worker_results = future.result()
                all_results.extend(worker_results)
        
        # All sessions should be cleaned up
        final_count = get_active_sessions_count()
        assert final_count == 0, f"All sessions should be cleaned up, got {final_count}"
        
        # Check we got expected results
        successful_results = [r for r in all_results if "error" not in r]
        assert len(successful_results) == 30, f"Should have 30 successful results, got {len(successful_results)}"
        
        final_stats = get_session_stats()
        assert final_stats["pool_stats"]["total_created"] > initial_stats["pool_stats"]["total_created"]
        assert final_stats["pool_stats"]["total_closed"] > initial_stats["pool_stats"]["total_closed"]
        assert final_stats["pool_stats"]["leaks_detected"] == 0, "Should have no leaks detected"
        
        print(f"✅ SUCCESS: Concurrent session management works - {len(successful_results)} operations completed")
    
    def test_session_statistics_tracking(self):
        """Test that session statistics are properly tracked"""
        
        initial_stats = get_session_stats()
        
        # Create and close multiple sessions
        for i in range(5):
            with managed_session(TestingSessionLocal) as db:
                # Execute a query
                db.execute("SELECT ?", (i,))
                db.fetchone()
        
        # Check statistics
        final_stats = get_session_stats()
        
        assert final_stats["active_sessions"] == 0, "Should have no active sessions"
        assert final_stats["pool_stats"]["total_created"] >= 5, "Should have created at least 5 sessions"
        assert final_stats["pool_stats"]["total_closed"] >= 5, "Should have closed at least 5 sessions"
        assert final_stats["pool_stats"]["leaks_detected"] == 0, "Should have no leaks detected"
        
        print(f"✅ SUCCESS: Session statistics tracking works")
        print(f"   Total created: {final_stats['pool_stats']['total_created']}")
        print(f"   Total closed: {final_stats['pool_stats']['total_closed']}")
        print(f"   Peak active: {final_stats['pool_stats']['peak_active']}")
    
    def test_leak_detection_reporting(self):
        """Test that session leaks are properly detected and reported"""
        
        initial_stats = get_session_stats()
        
        # Simulate a leak by manually registering but not unregistering
        session = TestingSessionLocal()
        session_id = id(session)
        
        # Manually register (simulating old behavior)
        register_session(session_id, {"test": "leak_simulation"})
        
        # Check that session is tracked
        assert get_active_sessions_count() == 1, "Session should be tracked"
        
        # Now manually unregister with leak flag
        unregister_session(session_id, closed_properly=False)
        
        # Check leak detection
        final_stats = get_session_stats()
        assert final_stats["pool_stats"]["leaks_detected"] > initial_stats["pool_stats"]["leaks_detected"]
        
        # Clean up the actual session
        session.close()
        
        print("✅ SUCCESS: Leak detection and reporting works")
    
    def test_get_db_dependency_integration(self):
        """Test that get_db dependency works with new session management"""
        
        # This tests the actual FastAPI dependency
        session_generator = get_db()
        
        initial_count = get_active_sessions_count()
        
        # Get a session from the dependency
        db = next(session_generator)
        session_id = id(db)
        
        # Session should be tracked
        assert get_active_sessions_count() == 1
        
        # Use the session
        result = db.execute("SELECT 1")
        result.fetchone()
        
        # Close the generator (simulating FastAPI cleanup)
        try:
            session_generator.close()
        except:
            pass
        
        # Session should be cleaned up
        final_count = get_active_sessions_count()
        assert final_count == 0, "Session should be cleaned up"
        
        print("✅ SUCCESS: get_db dependency integration works")

if __name__ == "__main__":
    print("🔒 Testing Database Session Fix Verification")
    print("=" * 50)
    
    pytest.main([__file__, "-v", "-s"])
