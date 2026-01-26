#!/usr/bin/env python3
"""
Test script for the new credential management system
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_path))

from app.credentials_service import IntegrationCredentialsService
from app.database import get_db, init_db


async def test_credential_management():
    """Test the complete credential management system"""
    print("🔐 Testing Credential Management System")
    print("=" * 50)
    
    try:
        # Initialize database
        print("🗄️ Initializing database...")
        await init_db()
        print("✅ Database initialized")
        
        # Get database session
        db_gen = get_db()
        db = next(db_gen)
        
        try:
            # Test storing Confluence credentials
            print("\n📝 Testing credential storage...")
            confluence_creds = {
                'type': 'confluence',
                'base_url': 'https://virangdoshi.atlassian.net',
                'username': 'virangdoshi@gmail.com',
                'api_token': 'test_token_12345'
            }
            
            success = IntegrationCredentialsService.store_credentials(
                db, 'confluence-test', 'confluence', confluence_creds
            )
            print(f"✅ Credential storage: {'Success' if success else 'Failed'}")
            
            # Test retrieving credentials
            print("\n🔍 Testing credential retrieval...")
            retrieved_creds = IntegrationCredentialsService.get_credentials(db, 'confluence-test')
            
            if retrieved_creds:
                print("✅ Credentials retrieved successfully")
                print(f"   Base URL: {retrieved_creds.get('base_url')}")
                print(f"   Username: {retrieved_creds.get('username')}")
                print(f"   API Token: {'Set' if retrieved_creds.get('api_token') else 'Not set'}")
            else:
                print("❌ Credential retrieval failed")
            
            # Test listing integrations
            print("\n📋 Testing integration listing...")
            integrations = IntegrationCredentialsService.list_active_integrations(db)
            print(f"✅ Found {len(integrations)} active integrations:")
            for integration in integrations:
                print(f"   - {integration['integration_name']} ({integration['integration_type']}) - {integration['connection_status']}")
            
            # Test connection validation
            print("\n🔗 Testing connection validation...")
            validation_results = IntegrationCredentialsService.validate_all_connections(db)
            print(f"✅ Validation completed:")
            print(f"   Total: {validation_results['total_integrations']}")
            print(f"   Connected: {validation_results['connected']}")
            print(f"   Failed: {validation_results['failed']}")
            print(f"   Unknown: {validation_results['unknown']}")
            
            # Test credential deletion
            print("\n🗑️ Testing credential deletion...")
            delete_success = IntegrationCredentialsService.delete_credentials(db, 'confluence-test')
            print(f"✅ Credential deletion: {'Success' if delete_success else 'Failed'}")
            
            # Verify deletion
            remaining_creds = IntegrationCredentialsService.get_credentials(db, 'confluence-test')
            print(f"✅ Verification: {'Credentials removed' if not remaining_creds else 'Credentials still exist'}")
            
        finally:
            db.close()
        
        print("\n🎉 Credential management test completed successfully!")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_credential_management())
