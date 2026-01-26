#!/usr/bin/env python3
"""
Test database connection and provide debugging info
"""
import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

def test_database():
    """Test database connection with detailed logging"""
    
    # Get database URL from environment
    database_url = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/security_review")
    
    print(f"🔍 Testing database connection...")
    print(f"Database URL: {database_url}")
    
    try:
        # Create engine
        engine = create_engine(database_url)
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1 as test"))
            row = result.fetchone()
            print(f"✅ Database connection successful: {row}")
            
            # Check if tables exist
            result = conn.execute(text("""
                SELECT table_name FROM information_schema.tables 
                WHERE table_schema = 'public' 
                ORDER BY table_name
            """))
            tables = [row[0] for row in result.fetchall()]
            print(f"📋 Tables found: {tables}")
            
            # Check analyses count
            if 'analysis' in tables:
                result = conn.execute(text("SELECT COUNT(*) FROM analysis"))
                count = result.fetchone()[0]
                print(f"📊 Analyses in database: {count}")
            else:
                print("⚠️  'analysis' table not found")
                
        return True
        
    except SQLAlchemyError as e:
        print(f"❌ Database connection failed: {e}")
        print(f"Error type: {type(e).__name__}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    success = test_database()
    sys.exit(0 if success else 1)
