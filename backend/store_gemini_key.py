#!/usr/bin/env python3
"""
Script to store Gemini API key in the database
"""

import asyncio
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app.services.api_key_service import ApiKeyService

async def store_gemini_key():
    """Store the Gemini API key in the database"""
    
    # Get the Gemini API key from environment
    gemini_key = os.getenv("GEMINI_API_KEY")
    
    if not gemini_key:
        print("❌ GEMINI_API_KEY not found in environment variables")
        return False
    
    print(f"✅ Found Gemini API key: {gemini_key[:20]}...")
    
    # Store the key in database
    result = await ApiKeyService.add_api_key(
        user_id="system",  # System user for default keys
        provider="gemini",
        api_key=gemini_key,
        key_name="Default Gemini Key"
    )
    
    if result.get("success"):
        print(f"✅ Gemini API key {result.get('action')} successfully")
        print(f"   Key ID: {result.get('key_id')}")
        print(f"   Provider: {result.get('provider')}")
        print(f"   Key Name: {result.get('key_name')}")
        return True
    else:
        print(f"❌ Failed to store Gemini API key: {result.get('error')}")
        return False

async def verify_gemini_key():
    """Verify the Gemini API key can be retrieved from database"""
    
    # Retrieve the key from database
    api_key = await ApiKeyService.get_latest_api_key(
        user_id="system",
        provider="gemini"
    )
    
    if api_key:
        print(f"✅ Successfully retrieved Gemini API key from database: {api_key[:20]}...")
        return True
    else:
        print("❌ Failed to retrieve Gemini API key from database")
        return False

if __name__ == "__main__":
    print("🔐 Storing Gemini API Key in Database")
    print("=" * 50)
    
    # Store the key
    success = asyncio.run(store_gemini_key())
    
    if success:
        print()
        print("🔍 Verifying Key Retrieval")
        print("=" * 50)
        
        # Verify retrieval
        verify_success = asyncio.run(verify_gemini_key())
        
        if verify_success:
            print()
            print("🎉 Gemini API key successfully stored and verified!")
            print("   You can now update the LLMService to use the database key.")
        else:
            print("❌ Verification failed")
    else:
        print("❌ Failed to store Gemini API key")
