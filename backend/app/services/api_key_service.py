"""
API Key Management Service
Handles encrypted storage and retrieval of user API keys
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import UserApiKeysTable, credential_manager, get_db
from app.logging_config import get_logger

logger = get_logger(__name__)

class ApiKeyService:
    """Service for managing user API keys with encryption"""
    
    @staticmethod
    async def add_api_key(
        user_id: str,
        provider: str,
        api_key: str,
        key_name: str
    ) -> Dict[str, Any]:
        """Add a new API key for a user"""
        try:
            db = next(get_db())
            try:
                # Check if key name already exists for this user
                existing = db.query(UserApiKeysTable).filter(
                    UserApiKeysTable.user_id == user_id,
                    UserApiKeysTable.key_name == key_name,
                    UserApiKeysTable.provider == provider
                ).first()
                
                if existing:
                    # Update existing key
                    existing.encrypted_api_key = credential_manager.encrypt_credentials({"api_key": api_key})
                    existing.is_active = True
                    existing.updated_at = datetime.utcnow()
                    key_id = existing.id
                    action = "updated"
                else:
                    # Create new key record
                    key_record = UserApiKeysTable(
                        id=str(uuid.uuid4()),
                        user_id=user_id,
                        provider=provider,
                        encrypted_api_key=credential_manager.encrypt_credentials({"api_key": api_key}),
                        key_name=key_name,
                        is_active=True,
                        created_at=datetime.utcnow()
                    )
                    db.add(key_record)
                    db.commit()
                    db.refresh(key_record)
                    key_id = key_record.id
                    action = "created"
                
                logger.info(f"API key {action} for user {user_id}, provider {provider}")
                return {
                    "success": True,
                    "key_id": key_id,
                    "action": action,
                    "provider": provider,
                    "key_name": key_name
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to add API key: {e}")
            return {"success": False, "error": str(e)}
    
    @staticmethod
    async def get_api_keys(user_id: str, provider: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all API keys for a user, optionally filtered by provider"""
        try:
            db = next(get_db())
            try:
                query = db.query(UserApiKeysTable).filter(
                    UserApiKeysTable.user_id == user_id,
                    UserApiKeysTable.is_active == True
                )
                
                if provider:
                    query = query.filter(UserApiKeysTable.provider == provider)
                
                keys = query.all()
                
                result = []
                for key in keys:
                    result.append({
                        "id": key.id,
                        "provider": key.provider,
                        "key_name": key.key_name,
                        "created_at": key.created_at,
                        "last_used": key.last_used,
                        "usage_count": key.usage_count
                    })
                
                return result
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get API keys: {e}")
            return []
    
    @staticmethod
    async def get_api_key(user_id: str, provider: str, key_id: str) -> Optional[str]:
        """Get a specific API key (decrypted)"""
        try:
            db = next(get_db())
            try:
                key_record = db.query(UserApiKeysTable).filter(
                    UserApiKeysTable.id == key_id,
                    UserApiKeysTable.user_id == user_id,
                    UserApiKeysTable.provider == provider,
                    UserApiKeysTable.is_active == True
                ).first()
                
                if not key_record:
                    return None
                
                # Decrypt the API key
                credentials = credential_manager.decrypt_credentials(key_record.encrypted_api_key)
                api_key = credentials.get("api_key")
                
                # Update usage statistics
                key_record.last_used = datetime.utcnow()
                key_record.usage_count += 1
                db.commit()
                
                return api_key
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get API key: {e}")
            return None
    
    @staticmethod
    async def get_latest_api_key(user_id: str, provider: str) -> Optional[str]:
        """Get the most recently used API key for a provider"""
        try:
            db = next(get_db())
            try:
                key_record = db.query(UserApiKeysTable).filter(
                    UserApiKeysTable.user_id == user_id,
                    UserApiKeysTable.provider == provider,
                    UserApiKeysTable.is_active == True
                ).order_by(UserApiKeysTable.last_used.desc().nullslast(), 
                         UserApiKeysTable.created_at.desc()).first()
                
                if not key_record:
                    return None
                
                # Decrypt the API key
                credentials = credential_manager.decrypt_credentials(key_record.encrypted_api_key)
                api_key = credentials.get("api_key")
                
                # Update usage statistics
                key_record.last_used = datetime.utcnow()
                key_record.usage_count += 1
                db.commit()
                
                return api_key
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get latest API key: {e}")
            return None
    
    @staticmethod
    async def delete_api_key(user_id: str, key_id: str) -> bool:
        """Delete (deactivate) an API key"""
        try:
            db = next(get_db())
            try:
                key_record = db.query(UserApiKeysTable).filter(
                    UserApiKeysTable.id == key_id,
                    UserApiKeysTable.user_id == user_id
                ).first()
                
                if not key_record:
                    return False
                
                key_record.is_active = False
                db.commit()
                
                logger.info(f"API key deactivated for user {user_id}")
                return True
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to delete API key: {e}")
            return False
    
    @staticmethod
    async def update_api_key_name(user_id: str, key_id: str, new_name: str) -> bool:
        """Update the display name of an API key"""
        try:
            db = next(get_db())
            try:
                key_record = db.query(UserApiKeysTable).filter(
                    UserApiKeysTable.id == key_id,
                    UserApiKeysTable.user_id == user_id,
                    UserApiKeysTable.is_active == True
                ).first()
                
                if not key_record:
                    return False
                
                key_record.key_name = new_name
                db.commit()
                
                logger.info(f"API key name updated for user {user_id}")
                return True
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to update API key name: {e}")
            return False
    
    @staticmethod
    async def validate_api_key(provider: str, api_key: str) -> bool:
        """Validate an API key by making a simple test request"""
        try:
            if provider == "openai":
                from openai import OpenAI
                client = OpenAI(api_key=api_key)
                # Test with a simple models list request
                client.models.list()
                return True
            elif provider == "anthropic":
                # Basic format check; full validation can be added with a lightweight API call
                if not api_key or len(api_key) < 20:
                    return False
                return True
            elif provider == "gemini":
                try:
                    import google.genai as genai

                    client = genai.Client(api_key=api_key)
                    pager = client.models.list()
                    next(iter(pager), None)
                    return True
                except Exception as ge:
                    logger.warning(f"Gemini API key validation failed: {ge}")
                    return False
            else:
                return False
                
        except Exception as e:
            logger.warning(f"API key validation failed for {provider}: {e}")
            return False
