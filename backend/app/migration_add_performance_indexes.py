#!/usr/bin/env python3
"""
Performance optimization migration for analyses table
Adds critical indexes for fast review loading
"""

import os
import sys
from sqlalchemy import create_engine, text

# Add the app directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def add_performance_indexes():
    """Add performance-critical indexes to analyses table"""
    
    # Database connection
    database_url = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/security_review")
    engine = create_engine(database_url)
    
    indexes = [
        # Primary query patterns
        "CREATE INDEX IF NOT EXISTS idx_analyses_timestamp_desc ON analyses(timestamp DESC);",
        "CREATE INDEX IF NOT EXISTS idx_analyses_document_id ON analyses(document_id);",
        "CREATE INDEX IF NOT EXISTS idx_analyses_status ON analyses(status);",
        
        # Sorting and filtering
        "CREATE INDEX IF NOT EXISTS idx_analyses_confidence_score ON analyses(confidence_score DESC);",
        "CREATE INDEX IF NOT EXISTS idx_analyses_started_at ON analyses(started_at DESC);",
        "CREATE INDEX IF NOT EXISTS idx_analyses_completed_at ON analyses(completed_at DESC);",
        
        # Composite indexes for common query patterns
        "CREATE INDEX IF NOT EXISTS idx_analyses_status_timestamp ON analyses(status, timestamp DESC);",
        "CREATE INDEX IF NOT EXISTS idx_analyses_document_timestamp ON analyses(document_id, timestamp DESC);",
        
        # Partial indexes for better performance
        "CREATE INDEX IF NOT EXISTS idx_analyses_completed ON analyses(timestamp DESC) WHERE status = 'completed';",
        "CREATE INDEX IF NOT EXISTS idx_analyses_failed ON analyses(timestamp DESC) WHERE status = 'failed';",
    ]
    
    with engine.connect() as conn:
        print("Adding performance indexes to analyses table...")
        
        for i, index_sql in enumerate(indexes, 1):
            try:
                result = conn.execute(text(index_sql))
                print(f"✓ Index {i}/{len(indexes)}: Created successfully")
            except Exception as e:
                print(f"✗ Index {i}/{len(indexes)}: Failed - {e}")
        
        # Verify indexes were created
        print("\nVerifying indexes...")
        result = conn.execute(text("""
            SELECT indexname, tablename 
            FROM pg_indexes 
            WHERE tablename = 'analyses' 
            ORDER BY indexname
        """))
        
        indexes = result.fetchall()
        print(f"Found {len(indexes)} indexes on analyses table:")
        for idx in indexes:
            print(f"  - {idx[0]}")
        
        conn.commit()
        print("\nPerformance indexes migration completed!")

if __name__ == "__main__":
    add_performance_indexes()
