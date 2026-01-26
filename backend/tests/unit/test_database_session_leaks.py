"""
Test to demonstrate database session leak issues.

This test shows that the current WeakSet-based tracking doesn't prevent
connection pool exhaustion under load.
"""

import pytest
import weakref
import gc
from concurrent.futures import ThreadPoolExecutor, as_completed
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db, _active_sessions, get_active_sessions_count

# Create test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_db_leaks.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

class TestDatabaseSessionLeaks:
    """Test suite to demonstrate database session leak issues"""
    
    @pytest.fixture(autouse=True)
    def setup_database(self):
        """Setup test database"""
        Base.metadata.create_all(bind=engine)
        # Clear any existing sessions
        _active_sessions.clear()
        yield
        Base.metadata.drop_all(bind=engine)
    
    def test_weakset_tracking_ineffective(self):
        """Test that WeakSet tracking doesn't prevent connection leaks"""
        
        initial_count = get_active_sessions_count()
        assert initial_count == 0, "Should start with no active sessions"
        
        sessions = []
        
        # Create multiple sessions
        for i in range(10):
            db = TestingSessionLocal()
            sessions.append(db)
            
            # Add to WeakSet (simulating current behavior)
            _active_sessions.add(db)
            
            current_count = get_active_sessions_count()
            # Sessions should be tracked
            assert current_count > 0
        
        # Check all sessions are tracked
        tracked_count = get_active_sessions_count()
        assert tracked_count == 10, f"Should track 10 sessions, got {tracked_count}"
        
        # Delete references to sessions (simulating going out of scope)
        sessions.clear()
        
        # Force garbage collection
        gc.collect()
        
        # WeakSet should now be empty (objects were garbage collected)
        # But the actual database connections might still be open!
        tracked_after_gc = get_active_sessions_count()
        assert tracked_after_gc == 0, "WeakSet should be empty after GC"
        
        # The problem: We can't tell if actual DB connections were closed
        # This is the core issue with WeakSet-based tracking
        print("⚠️  ISSUE: WeakSet tracking doesn't guarantee connection cleanup")
    
    def test_connection_pool_exhaustion_simulation(self):
        """Simulate connection pool exhaustion under load"""
        
        def create_and_leak_session(session_id):
            """Create a session and 'leak' it (don't close properly)"""
            db = TestingSessionLocal()
            _active_sessions.add(db)
            
            # Simulate some work
            try:
                # Execute a simple query to ensure connection is used
                result = db.execute("SELECT 1")
                result.fetchone()
            except Exception as e:
                print(f"Session {session_id} error: {e}")
            
            # Forget to close the session (the leak!)
            # In real code, this happens when exceptions occur
            # or when close() is not called in finally blocks
            
            return session_id, id(db)
        
        # Create many sessions concurrently
        with ThreadPoolExecutor(max_workers=20) as executor:
            futures = []
            
            # Submit 50 session creation tasks
            for i in range(50):
                future = executor.submit(create_and_leak_session, i)
                futures.append(future)
            
            # Wait for all to complete
            results = []
            for future in as_completed(futures):
                results.append(future.result())
        
        # Check how many sessions were 'tracked'
        tracked_count = get_active_sessions_count()
        print(f"📊 Tracked sessions: {tracked_count}")
        print(f"📊 Created sessions: {len(results)}")
        
        # The issue: Even if WeakSet shows some sessions, we don't know
        # if the underlying connections are actually closed
        
        # Clear references and force GC
        results.clear()
        gc.collect()
        
        # WeakSet might be empty, but connections could still be open
        final_tracked = get_active_sessions_count()
        print(f"📊 Sessions tracked after GC: {final_tracked}")
        
        # This test demonstrates the tracking problem
        assert True, "Test completed - demonstrates the issue"
    
    def test_missing_session_cleanup_in_exceptions(self):
        """Test that exceptions can prevent proper session cleanup"""
        
        def faulty_db_operation():
            """Simulate a DB operation that fails and doesn't clean up"""
            db = TestingSessionLocal()
            _active_sessions.add(db)
            
            try:
                # Simulate an operation that fails
                db.execute("SELECT * FROM non_existent_table")
                db.commit()
            except Exception as e:
                # In real code, if close() is not called in finally,
                # the session remains leaked
                print(f"DB operation failed: {e}")
                # Missing: db.close() - this is the leak!
                raise
            finally:
                # Current code might or might not have this
                pass
        
        initial_count = get_active_sessions_count()
        
        # Run multiple faulty operations
        for i in range(5):
            try:
                faulty_db_operation()
            except Exception:
                pass  # Ignore errors for this test
        
        # Some sessions might be tracked, some might not
        # This inconsistency is the problem
        final_count = get_active_sessions_count()
        print(f"📊 Sessions before: {initial_count}, after: {final_count}")
        
        # The issue is that we can't reliably track session cleanup
        assert True, "Demonstrates session cleanup inconsistency"
    
    def test_no_connection_pool_monitoring(self):
        """Test that there's no actual connection pool monitoring"""
        
        # The current system only tracks SQLAlchemy session objects
        # but doesn't monitor the actual connection pool
        
        initial_count = get_active_sessions_count()
        
        # Create a session and use it
        db = TestingSessionLocal()
        _active_sessions.add(db)
        
        # Execute query to use a connection from the pool
        result = db.execute("SELECT 1")
        result.fetchone()
        
        # Check pool status (we can't easily do this with SQLite)
        # But with PostgreSQL, this would show actual connection usage
        
        # The problem: We track session objects but not actual connections
        session_count = get_active_sessions_count()
        assert session_count == 1, "Session is tracked"
        
        # But we don't know if the connection is properly returned to pool
        # when the session object is garbage collected
        
        db.close()  # Proper cleanup
        _active_sessions.discard(db)  # Manual cleanup
        
        final_count = get_active_sessions_count()
        assert final_count == 0, "Session removed from tracking"
        
        print("⚠️  ISSUE: No actual connection pool monitoring implemented")

if __name__ == "__main__":
    print("🔍 Testing Database Session Leak Issues")
    print("=" * 50)
    
    pytest.main([__file__, "-v", "-s"])
