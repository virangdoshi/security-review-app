#!/usr/bin/env python3
"""
Database initialization script
Creates all database tables and applies safe migrations
"""

import asyncio
import os
import sys

# Add the parent directory to the path so we can import from app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Load .env from backend or project root so DATABASE_URL is set
try:
    from dotenv import load_dotenv
    load_dotenv()
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
except ImportError:
    pass

from app.database import Base, engine
from app.migration_manager import get_migration_manager
from sqlalchemy import text


async def initialize_database():
    """Initialize all database tables and apply migrations"""
    print("🔧 Initializing database...")
    
    try:
        # Create all base tables
        print("📋 Creating database tables...")
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created successfully!")
        
        # Apply safe migrations
        print("🔄 Applying database migrations...")
        migration_manager = get_migration_manager()
        
        # Show migration status
        status = migration_manager.get_migration_status()
        print(f"📊 Migration status: {status['applied_count']}/{status['total_count']} applied")
        
        if status['pending_count'] > 0:
            print(f"⏳ Applying {status['pending_count']} pending migrations...")
            success = migration_manager.migrate_up()
            
            if not success:
                print("❌ Migration failed!")
                return False
            else:
                print("✅ All migrations applied successfully!")
        else:
            print("✅ No pending migrations")
        
        # Test database connection
        print("🔗 Testing database connection...")
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            print(f"✅ Database connection successful: {result.fetchone()}")
        
        # List all tables (MySQL: TABLE_SCHEMA = DATABASE(); PostgreSQL: 'public')
        print("📊 Database tables created:")
        with engine.connect() as connection:
            schema_filter = "DATABASE()" if "mysql" in os.getenv("DATABASE_URL", "") else "'public'"
            result = connection.execute(text(f"""
                SELECT TABLE_NAME FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = {schema_filter}
                ORDER BY TABLE_NAME
            """))
            tables = result.fetchall()
            for table in tables:
                print(f"  📄 {table[0]}")
        
        # Show final migration status
        final_status = migration_manager.get_migration_status()
        print(f"🎉 Database initialization complete!")
        print(f"📈 Final migration status: {final_status['applied_count']}/{final_status['total_count']} migrations applied")
        
        return True
        
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        raise

if __name__ == "__main__":
    success = asyncio.run(initialize_database())
    sys.exit(0 if success else 1)
