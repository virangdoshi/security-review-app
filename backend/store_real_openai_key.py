#!/usr/bin/env python3
"""
Store real OpenAI key for testing
"""

import getpass
import os
import sys

# Add the parent directory to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.credentials_service import IntegrationCredentialsService
from app.database import get_db


def store_openai_key():
    """Store OpenAI API key from user input"""
    print("🔑 Store OpenAI API Key")
    print("=" * 40)
    
    # Get the API key from user input (secure)
    api_key = getpass.getpass("Enter your OpenAI API key (sk-...): ")
    
    if not api_key:
        print("❌ No API key provided")
        return False
    
    if not api_key.startswith('sk-'):
        print("❌ Invalid OpenAI API key format (should start with 'sk-')")
        return False
    
    try:
        db = next(get_db())
        
        # Store the key
        print("📝 Storing OpenAI API key...")
        success = IntegrationCredentialsService.store_openai_key(db, api_key)
        
        if success:
            print("✅ OpenAI API key stored successfully")
            
            # Verify it was stored
            has_key = IntegrationCredentialsService.has_openai_key(db)
            print(f"✅ Verification: Key exists in database: {has_key}")
            
            # Test retrieval
            retrieved_key = IntegrationCredentialsService.get_openai_key(db)
            if retrieved_key == api_key:
                print("✅ Verification: Key retrieval successful")
            else:
                print("❌ Verification: Key retrieval failed")
                return False
            
            return True
        else:
            print("❌ Failed to store OpenAI API key")
            return False
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

if __name__ == "__main__":
    # Set test environment
    os.environ['SECRET_KEY'] = 'test-secret-key-for-testing-only'
    
    success = store_openai_key()
    
    if success:
        print("\n🎉 OpenAI API key stored successfully!")
        print("You can now test the integration with: python3 test_openai_key.py")
    else:
        print("\n❌ Failed to store OpenAI API key")
        sys.exit(1)
