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
    """Add performance-critical indexes to analyses table (MySQL)."""
    database_url = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://user:QJ5%2AzBV%2Cy%7DX%5EP0x%40@127.0.0.1:3306/security_review",
    )
    engine = create_engine(database_url)

    # MySQL: no IF NOT EXISTS for CREATE INDEX; skip duplicates. No partial indexes.
    index_sqls = [
        "CREATE INDEX idx_analyses_timestamp_desc ON analyses(timestamp DESC)",
        "CREATE INDEX idx_analyses_document_id ON analyses(document_id)",
        "CREATE INDEX idx_analyses_status ON analyses(status)",
        "CREATE INDEX idx_analyses_confidence_score ON analyses(confidence_score DESC)",
        "CREATE INDEX idx_analyses_started_at ON analyses(started_at DESC)",
        "CREATE INDEX idx_analyses_completed_at ON analyses(completed_at DESC)",
        "CREATE INDEX idx_analyses_status_timestamp ON analyses(status, timestamp DESC)",
        "CREATE INDEX idx_analyses_document_timestamp ON analyses(document_id, timestamp DESC)",
    ]

    with engine.connect() as conn:
        print("Adding performance indexes to analyses table (MySQL)...")
        for i, index_sql in enumerate(index_sqls, 1):
            try:
                conn.execute(text(index_sql))
                conn.commit()
                print(f"✓ Index {i}/{len(index_sqls)}: Created successfully")
            except Exception as e:
                if "Duplicate key name" in str(e) or "1061" in str(e):
                    print(f"✓ Index {i}/{len(index_sqls)}: Already exists")
                else:
                    print(f"✗ Index {i}/{len(index_sqls)}: Failed - {e}")

        # Verify (MySQL: SHOW INDEX or information_schema)
        print("\nVerifying indexes...")
        result = conn.execute(text("SHOW INDEX FROM analyses"))
        rows = result.fetchall()
        names = sorted(set(r[2] for r in rows))  # Key_name
        print(f"Found {len(names)} indexes on analyses table:")
        for name in names:
            print(f"  - {name}")
        print("\nPerformance indexes migration completed!")

if __name__ == "__main__":
    add_performance_indexes()
