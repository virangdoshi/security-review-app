#!/usr/bin/env python3
"""
Migration script to add source_url column to documents table
"""

import sys

from app.database import DATABASE_URL
from sqlalchemy import create_engine, text


def add_source_url_column():
    """Add source_url column to documents table if it doesn't exist"""
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        # Check if column already exists
        result = conn.execute(text("""
            SELECT COUNT(*) as count 
            FROM pragma_table_info('documents') 
            WHERE name = 'source_url'
        """))
        
        column_exists = result.fetchone()[0] > 0
        
        if not column_exists:
            print("Adding source_url column to documents table...")
            conn.execute(text("ALTER TABLE documents ADD COLUMN source_url STRING"))
            conn.commit()
            print("✅ source_url column added successfully")
        else:
            print("✅ source_url column already exists")
        
        # Verify the column was added
        result = conn.execute(text("""
            SELECT COUNT(*) as count 
            FROM pragma_table_info('documents') 
            WHERE name = 'source_url'
        """))
        
        column_exists = result.fetchone()[0] > 0
        if column_exists:
            print("✅ Verification successful - source_url column is present")
        else:
            print("❌ Verification failed - source_url column not found")
            sys.exit(1)

if __name__ == "__main__":
    add_source_url_column()
