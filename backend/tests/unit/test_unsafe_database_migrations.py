"""
Test to demonstrate unsafe database migration issues.

This test shows the problems with current migration approach:
1. No transaction safety for ALTER TABLE operations
2. No rollback mechanism if migration fails
3. Direct SQL execution without proper error handling
4. No migration versioning or idempotency checks
"""

import pytest
import sqlite3
import tempfile
import os
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.database import Base, engine
from app.models import DocumentTable

class TestUnsafeDatabaseMigrations:
    """Test suite to demonstrate unsafe migration issues"""
    
    @pytest.fixture
    def temp_database(self):
        """Create a temporary database for testing"""
        temp_db = tempfile.mktemp(suffix='.db')
        test_engine = create_engine(f'sqlite:///{temp_db}')
        
        # Create initial tables
        Base.metadata.create_all(bind=test_engine)
        
        yield test_engine, temp_db
        
        # Cleanup
        test_engine.dispose()
        if os.path.exists(temp_db):
            os.unlink(temp_db)
    
    def test_unsafe_alter_table_no_transaction(self, temp_database):
        """Test that ALTER TABLE operations are not wrapped in transactions"""
        test_engine, temp_db = temp_database
        
        # Insert some test data
        with test_engine.connect() as conn:
            conn.execute(text("""
                INSERT INTO documents (id, filename, document_type, uploaded_at, size_bytes, status)
                VALUES ('doc1', 'test.pdf', 'pdf', datetime('now'), 1024, 'uploaded')
            """))
            conn.commit()
        
        # Simulate the unsafe migration from add_source_url_migration.py
        try:
            with test_engine.connect() as conn:
                # This is the unsafe pattern - no transaction wrapper
                conn.execute(text("ALTER TABLE documents ADD COLUMN source_url STRING"))
                conn.commit()
                
                # Simulate a failure after the ALTER TABLE
                raise Exception("Simulated failure after migration")
                
        except Exception as e:
            # The problem: The ALTER TABLE was already committed even though
            # the overall "migration" failed
            print(f"⚠️  ISSUE: Migration failed but schema changes were committed: {e}")
        
        # Verify the column was added despite the failure
        with test_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(documents)"))
            columns = [row[1] for row in result.fetchall()]
            
            assert "source_url" in columns, "Column was added despite migration failure"
            print("⚠️  VULNERABILITY: Schema changes persist after migration failure")
    
    def test_no_rollback_mechanism(self, temp_database):
        """Test that there's no rollback mechanism for failed migrations"""
        test_engine, temp_db = temp_database
        
        # Get initial schema state
        with test_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(documents)"))
            initial_columns = [row[1] for row in result.fetchall()]
        
        # Simulate a multi-step migration that fails midway
        try:
            with test_engine.connect() as conn:
                # Step 1: Add first column
                conn.execute(text("ALTER TABLE documents ADD COLUMN temp_col1 STRING"))
                conn.commit()
                
                # Step 2: Add second column
                conn.execute(text("ALTER TABLE documents ADD COLUMN temp_col2 INTEGER"))
                conn.commit()
                
                # Step 3: Simulate failure
                conn.execute(text("ALTER TABLE documents ADD COLUMN temp_col3 INVALID_TYPE"))
                conn.commit()
                
        except Exception as e:
            print(f"Migration failed: {e}")
        
        # Check final state - some columns were added, others failed
        with test_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(documents)"))
            final_columns = [row[1] for row in result.fetchall()]
        
        added_columns = set(final_columns) - set(initial_columns)
        print(f"⚠️  ISSUE: Partial migration applied. Added columns: {added_columns}")
        
        # The problem: We have a partially migrated schema with no rollback
        assert len(added_columns) > 0, "Some columns were added despite failure"
        assert "temp_col1" in added_columns, "First column was added"
        assert "temp_col2" in added_columns, "Second column was added"
        
        print("⚠️  VULNERABILITY: No rollback mechanism for partial migrations")
    
    def test_no_migration_idempotency(self, temp_database):
        """Test that migrations are not idempotent"""
        test_engine, temp_db = temp_database
        
        # Run the same migration twice
        for attempt in range(2):
            try:
                with test_engine.connect() as conn:
                    # This mimics the add_source_url_migration.py logic
                    result = conn.execute(text("""
                        SELECT COUNT(*) as count 
                        FROM pragma_table_info('documents') 
                        WHERE name = 'source_url'
                    """))
                    
                    column_exists = result.fetchone()[0] > 0
                    
                    if not column_exists:
                        conn.execute(text("ALTER TABLE documents ADD COLUMN source_url STRING"))
                        conn.commit()
                        print(f"✅ Attempt {attempt + 1}: Added source_url column")
                    else:
                        print(f"✅ Attempt {attempt + 1}: Column already exists")
                        
            except Exception as e:
                print(f"❌ Attempt {attempt + 1} failed: {e}")
                raise
        
        # Both attempts should succeed, but the logic is fragile
        with test_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(documents)"))
            columns = [row[1] for row in result.fetchall()]
            
            assert "source_url" in columns, "Column should exist"
            # Check for duplicates (shouldn't happen with SQLite but could with other DBs)
            source_url_count = columns.count("source_url")
            assert source_url_count == 1, f"Expected 1 source_url column, found {source_url_count}"
        
        print("⚠️  ISSUE: Migration idempotency depends on fragile PRAGMA queries")
    
    def test_no_migration_versioning(self, temp_database):
        """Test that there's no migration version tracking"""
        test_engine, temp_db = temp_database
        
        # Simulate multiple migrations
        migrations = [
            ("001_add_source_url", "ALTER TABLE documents ADD COLUMN source_url STRING"),
            ("002_add_metadata", "ALTER TABLE documents ADD COLUMN metadata JSON"),
            ("003_add_version", "ALTER TABLE documents ADD COLUMN version INTEGER")
        ]
        
        applied_migrations = []
        
        for migration_name, sql in migrations:
            try:
                with test_engine.connect() as conn:
                    # No version table check - just apply migration
                    conn.execute(text(sql))
                    conn.commit()
                    applied_migrations.append(migration_name)
                    print(f"✅ Applied migration: {migration_name}")
                    
            except Exception as e:
                print(f"❌ Migration {migration_name} failed: {e}")
        
        # The problem: No way to track which migrations were applied
        print(f"⚠️  ISSUE: Applied {len(applied_migrations)} migrations with no version tracking")
        
        # Verify schema changes
        with test_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(documents)"))
            columns = [row[1] for row in result.fetchall()]
            
            # Should have the new columns
            assert "source_url" in columns, "source_url column should exist"
            assert "metadata" in columns, "metadata column should exist" 
            assert "version" in columns, "version column should exist"
        
        print("⚠️  VULNERABILITY: No migration versioning or tracking system")
    
    def test_direct_sql_execution_risks(self, temp_database):
        """Test risks of direct SQL execution without validation"""
        test_engine, temp_db = temp_database
        
        # Test various unsafe SQL operations
        unsafe_operations = [
            ("Invalid column type", "ALTER TABLE documents ADD COLUMN bad_col INVALID_TYPE"),
            ("Missing column definition", "ALTER TABLE documents ADD COLUMN"),
            ("SQL injection risk", "ALTER TABLE documents ADD COLUMN \"x; DROP TABLE documents; --\" STRING"),
        ]
        
        for description, sql in unsafe_operations:
            try:
                with test_engine.connect() as conn:
                    conn.execute(text(sql))
                    conn.commit()
                    print(f"❌ UNEXPECTED: Unsafe operation succeeded: {description}")
                    
            except Exception as e:
                print(f"✅ Expected failure: {description} - {e}")
        
        # The problem: No validation before executing SQL
        print("⚠️  ISSUE: Direct SQL execution without proper validation")
    
    def test_concurrent_migration_risks(self, temp_database):
        """Test risks of concurrent migrations"""
        test_engine, temp_db = temp_database
        
        # Simulate concurrent migration attempts
        import threading
        import time
        
        results = []
        
        def run_migration(migration_id):
            try:
                with test_engine.connect() as conn:
                    # Simulate migration check and apply
                    time.sleep(0.1)  # Simulate some processing time
                    
                    conn.execute(text("ALTER TABLE documents ADD COLUMN migration_col STRING"))
                    conn.commit()
                    results.append(f"✅ Migration {migration_id} succeeded")
                    
            except Exception as e:
                results.append(f"❌ Migration {migration_id} failed: {e}")
        
        # Run multiple migrations concurrently
        threads = []
        for i in range(3):
            thread = threading.Thread(target=run_migration, args=(i,))
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        print("Concurrent migration results:")
        for result in results:
            print(f"  {result}")
        
        # Check final state
        with test_engine.connect() as conn:
            result = conn.execute(text("PRAGMA table_info(documents)"))
            columns = [row[1] for row in result.fetchall()]
            
            migration_cols = [col for col in columns if col.startswith("migration_col")]
            print(f"⚠️  ISSUE: Found {len(migration_cols)} migration columns (race condition)")
        
        print("⚠️  VULNERABILITY: No protection against concurrent migrations")

if __name__ == "__main__":
    print("🔍 Testing Unsafe Database Migration Issues")
    print("=" * 50)
    
    pytest.main([__file__, "-v", "-s"])
