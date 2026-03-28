#!/usr/bin/env python3
"""
Migration script to add source_url column to documents table (MySQL).
"""

import sys

from app.database import DATABASE_URL
from sqlalchemy import create_engine, text


def add_source_url_column():
    """Add source_url column to documents table if it doesn't exist"""
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # Check if column already exists (MySQL information_schema)
        result = conn.execute(text("""
            SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND COLUMN_NAME = 'source_url'
        """))
        column_exists = result.fetchone()[0] > 0

        if not column_exists:
            print("Adding source_url column to documents table...")
            conn.execute(text("ALTER TABLE documents ADD COLUMN source_url VARCHAR(512)"))
            conn.commit()
            print("✅ source_url column added successfully")
        else:
            print("✅ source_url column already exists")

        result = conn.execute(text("""
            SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'documents' AND COLUMN_NAME = 'source_url'
        """))
        if result.fetchone()[0] > 0:
            print("✅ Verification successful - source_url column is present")
        else:
            print("❌ Verification failed - source_url column not found")
            sys.exit(1)


if __name__ == "__main__":
    add_source_url_column()
