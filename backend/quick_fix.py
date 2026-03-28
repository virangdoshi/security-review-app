#!/usr/bin/env python3
"""
Quick fix for database and API issues
"""
import asyncio
import os
import sys

async def fix_database():
    """Initialize database if needed"""
    try:
        print("🔧 Initializing database...")
        from app.database import init_db
        await init_db()
        print("✅ Database initialized successfully")
        return True
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        return False

async def test_api_endpoint():
    """Test the analyses endpoint"""
    try:
        print("🔍 Testing API endpoint...")
        from app.services.analysis_service import AnalysisService
        from app.database import SessionLocal
        
        db = SessionLocal()
        try:
            service = AnalysisService(db)
            analyses = await service.list_analyses(skip=0, limit=5)
            print(f"✅ API endpoint working, found {len(analyses)} analyses")
            return True
        finally:
            db.close()
    except Exception as e:
        print(f"❌ API endpoint test failed: {e}")
        return False

async def main():
    print("🚀 Quick fix for 'Loading security reviews...' issue")
    print("=" * 50)
    
    # Test database connection
    db_ok = await fix_database()
    
    # Test API endpoint
    api_ok = await test_api_endpoint()
    
    if db_ok and api_ok:
        print("\n✅ Issue appears to be fixed!")
        print("The backend should now respond to frontend requests.")
    else:
        print("\n❌ Issues still exist.")
        print("Common solutions:")
        print("1. Start Cloud SQL proxy: ./start-cloud-sql-proxy.sh (or ensure PostgreSQL on localhost:5432)")
        print("2. Check DATABASE_URL in .env (use 127.0.0.1:5432 with ?sslmode=disable for proxy)")
        print("3. Start services with: docker-compose up -d")

if __name__ == "__main__":
    asyncio.run(main())
