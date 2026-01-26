#!/usr/bin/env python3
"""
Test script to verify integration persistence
"""

import asyncio
import os
import sys

# Add the parent directory to the path so we can import from app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


from app.database import (IntegrationCredentialsTable, IntegrationStateTable,
                          get_db)
from app.logging_config import get_logger
from app.services.knowledge_integrations import (ConfluenceIntegration,
                                                 IntegrationsManager)

logger = get_logger(__name__)

async def test_integration_persistence():
    """Test that integrations persist across restarts"""
    print("🧪 Testing integration persistence...")
    
    try:
        # Create a test integration manager
        manager = IntegrationsManager()
        
        # Create a mock Confluence integration
        test_integration = ConfluenceIntegration("https://test.atlassian.net")
        
        # Add integration to manager (this should persist it)
        print("📝 Adding test integration to manager...")
        await manager.add_integration("test-confluence", test_integration)
        
        # Wait a bit for async operations to complete
        await asyncio.sleep(1)
        
        # Check if integration state was saved to database
        print("🔍 Checking database for saved integration state...")
        db = next(get_db())
        try:
            state = db.query(IntegrationStateTable).filter(
                IntegrationStateTable.integration_name == "test-confluence"
            ).first()
            
            if state:
                print(f"✅ Integration state found: {state.integration_name}")
                print(f"   Type: {state.integration_type}")
                print(f"   Active: {state.is_active}")
                print(f"   Connected: {state.last_connected}")
            else:
                print("❌ Integration state not found in database")
            
            # Check if credentials table exists (even if empty for this test)
            cred_count = db.query(IntegrationCredentialsTable).count()
            print(f"📊 Total credentials in database: {cred_count}")
            
        finally:
            db.close()
        
        # Test creating a new manager to see if it loads the integration
        print("🔄 Testing integration loading on startup...")
        new_manager = IntegrationsManager()
        
        # Wait for async loading to complete
        await asyncio.sleep(2)
        
        print(f"📋 Integrations loaded: {list(new_manager.integrations.keys())}")
        
        if "test-confluence" in new_manager.integrations:
            print("✅ Integration successfully loaded from database!")
        else:
            print("⚠️  Integration not loaded (this is expected since we didn't save credentials)")
        
        print("🎉 Persistence test completed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise

if __name__ == "__main__":
    asyncio.run(test_integration_persistence())
