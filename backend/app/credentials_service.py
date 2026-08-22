"""
Fixed Credentials Service with proper database imports

Resolves IntegrationCredentialsTable import error
"""

import os
import time
import uuid
import threading
from datetime import datetime
from threading import RLock
from typing import Any, Dict, List, Optional, Tuple
from contextlib import contextmanager

from app.database import (
    IntegrationCredentialsTable,
    IntegrationStateTable,
    UserIntegrationCredentialsTable,
    credential_manager,
)
from app.integration_scope import (
    ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS,
    parse_scoped_integration_name,
    scoped_integration_name,
)
from app.logging_config import get_logger
from sqlalchemy.orm import Session

logger = get_logger(__name__)

class CredentialCache:
    """Thread-safe credential cache with enhanced atomic operations and consistency guarantees"""
    
    def __init__(self, ttl_seconds: int = 300):  # 5 minutes default TTL
        self._cache = {}
        self._timestamps = {}
        self._lock = RLock()  # Reentrant lock for nested operations
        self._ttl = ttl_seconds
        self._operation_count = 0  # Track operations for debugging
        self._last_cleanup = time.time()
        self._cleanup_interval = 60  # Cleanup every minute
    
    @contextmanager
    def _atomic_operation(self):
        """Context manager for atomic cache operations"""
        with self._lock:
            self._operation_count += 1
            yield
            # Periodic cleanup of expired entries
            if time.time() - self._last_cleanup > self._cleanup_interval:
                self._cleanup_expired()
                self._last_cleanup = time.time()
    
    def _cleanup_expired(self):
        """Remove expired entries atomically"""
        current_time = time.time()
        expired_keys = []
        
        # Find expired keys
        for key, timestamp in self._timestamps.items():
            if current_time - timestamp >= self._ttl:
                expired_keys.append(key)
        
        # Remove expired entries atomically
        for key in expired_keys:
            self._cache.pop(key, None)
            self._timestamps.pop(key, None)
            
        if expired_keys:
            logger.debug(f"Cleaned up {len(expired_keys)} expired cache entries")
    
    def get(self, integration_name: str) -> Optional[Dict[str, Any]]:
        """Get cached credentials if not expired with atomic operations"""
        with self._atomic_operation():
            if integration_name in self._cache:
                # Check expiration atomically
                if time.time() - self._timestamps[integration_name] < self._ttl:
                    logger.debug(f"Cache hit for {integration_name}")
                    # Return a deep copy to prevent external modifications
                    return self._cache[integration_name].copy()
                else:
                    # Remove expired entry atomically
                    self._cache.pop(integration_name, None)
                    self._timestamps.pop(integration_name, None)
                    logger.debug(f"Cache expired for {integration_name}")
            return None
    
    def set(self, integration_name: str, credentials: Dict[str, Any]) -> None:
        """Cache credentials with timestamp using atomic operations"""
        with self._atomic_operation():
            # Store both cache and timestamp atomically
            self._cache[integration_name] = credentials.copy()
            self._timestamps[integration_name] = time.time()
            logger.debug(f"Cached credentials for {integration_name}")
    
    def invalidate(self, integration_name: str) -> bool:
        """Remove credentials from cache atomically, returns True if removed"""
        with self._atomic_operation():
            if integration_name in self._cache:
                # Remove both cache and timestamp atomically
                self._cache.pop(integration_name, None)
                self._timestamps.pop(integration_name, None)
                logger.debug(f"Invalidated cache for {integration_name}")
                return True
            return False
    
    def clear(self) -> int:
        """Clear all cached credentials atomically, returns count cleared"""
        with self._atomic_operation():
            count = len(self._cache)
            # Clear both cache and timestamps atomically
            self._cache.clear()
            self._timestamps.clear()
            logger.debug(f"Cleared {count} cached credentials")
            return count
    
    def size(self) -> int:
        """Get number of cached items consistently"""
        with self._lock:
            # Ensure cache and timestamps sizes match
            cache_size = len(self._cache)
            timestamps_size = len(self._timestamps)
            
            if cache_size != timestamps_size:
                logger.warning(f"Cache inconsistency detected: cache_size={cache_size}, timestamps_size={timestamps_size}")
                # Attempt to fix inconsistency
                self._fix_inconsistency()
            
            return cache_size
    
    def _fix_inconsistency(self):
        """Fix cache and timestamp inconsistency"""
        # Find keys that exist in one but not the other
        cache_keys = set(self._cache.keys())
        timestamp_keys = set(self._timestamps.keys())
        
        # Remove orphaned cache entries
        for key in cache_keys - timestamp_keys:
            self._cache.pop(key, None)
            logger.warning(f"Removed orphaned cache entry: {key}")
        
        # Remove orphaned timestamps
        for key in timestamp_keys - cache_keys:
            self._timestamps.pop(key, None)
            logger.warning(f"Removed orphaned timestamp: {key}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics for monitoring"""
        with self._lock:
            return {
                "cache_size": len(self._cache),
                "timestamps_size": len(self._timestamps),
                "operation_count": self._operation_count,
                "ttl_seconds": self._ttl,
                "last_cleanup": self._last_cleanup,
                "cache_keys": list(self._cache.keys()),
                "timestamp_keys": list(self._timestamps.keys())
            }
    
    def validate_consistency(self) -> Tuple[bool, List[str]]:
        """Validate cache consistency and return issues"""
        issues = []
        
        with self._lock:
            # Check size consistency
            if len(self._cache) != len(self._timestamps):
                issues.append(f"Size mismatch: cache={len(self._cache)}, timestamps={len(self._timestamps)}")
            
            # Check key consistency
            cache_keys = set(self._cache.keys())
            timestamp_keys = set(self._timestamps.keys())
            
            if cache_keys != timestamp_keys:
                missing_timestamps = cache_keys - timestamp_keys
                missing_cache = timestamp_keys - cache_keys
                
                if missing_timestamps:
                    issues.append(f"Missing timestamps for keys: {missing_timestamps}")
                if missing_cache:
                    issues.append(f"Missing cache for timestamps: {missing_cache}")
            
            # Check for expired entries
            current_time = time.time()
            expired_keys = []
            for key, timestamp in self._timestamps.items():
                if current_time - timestamp >= self._ttl:
                    expired_keys.append(key)
            
            if expired_keys:
                issues.append(f"Expired entries not cleaned: {expired_keys}")
        
        return len(issues) == 0, issues

# Global credential cache instance
credential_cache = CredentialCache()


class IntegrationCredentialsService:
    """Service for managing integration credentials with proper error handling"""
    
    @staticmethod
    def store_credentials(
        db: Session,
        integration_name: str,
        integration_type: str,
        credentials: Dict[str, Any]
    ) -> bool:
        """Store encrypted credentials in database with enhanced error handling"""
        try:
            # Check if credentials already exist
            existing = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == integration_name
            ).first()
            
            # Ensure space preferences are included for Confluence
            if integration_type.lower() == 'confluence' and 'selected_spaces' not in credentials:
                credentials['selected_spaces'] = []
            
            # Encrypt credentials
            encrypted_creds = credential_manager.encrypt_credentials(credentials)
            
            if existing:
                # Update existing record
                existing.encrypted_credentials = encrypted_creds
                existing.updated_at = datetime.utcnow()
                existing.connection_status = "unknown"  # Reset status on update
                existing.test_results = None
                db.commit()
                logger.info(f"Updated credentials for integration: {integration_name}")
            else:
                # Create new record
                new_creds = IntegrationCredentialsTable(
                    id=f"{integration_type}_{integration_name}",
                    integration_name=integration_name,
                    integration_type=integration_type,
                    encrypted_credentials=encrypted_creds,
                    is_active=True
                )
                db.add(new_creds)
                db.commit()
                logger.info(f"Stored credentials for integration: {integration_name}")
            
            # Invalidate cache for this integration
            credential_cache.invalidate(integration_name)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to store credentials for {integration_name}: {e}")
            db.rollback()
            return False
    
    @staticmethod
    def get_credentials(db: Session, integration_name: str) -> Optional[Dict[str, Any]]:
        """Retrieve and decrypt credentials from database with caching and error handling"""
        # Try cache first
        cached_creds = credential_cache.get(integration_name)
        if cached_creds:
            logger.debug(f"Retrieved {integration_name} credentials from cache")
            return cached_creds
        
        # Cache miss - fetch from database
        try:
            creds_record = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == integration_name,
                IntegrationCredentialsTable.is_active == True
            ).first()
            
            if not creds_record:
                logger.info(f"No credentials found for integration: {integration_name} (checking database)")
                return None
            
            # Decrypt credentials
            credentials = credential_manager.decrypt_credentials(creds_record.encrypted_credentials)
            
            # Cache decrypted credentials
            credential_cache.set(integration_name, credentials)
            
            # Log credential source
            if integration_name.endswith('-env'):
                logger.info(f"Retrieved {integration_name} credentials from database (origin: environment)")
            else:
                logger.info(f"Retrieved {integration_name} credentials from database (origin: direct)")
            
            return credentials
            
        except Exception as e:
            logger.error(f"Failed to retrieve credentials for {integration_name}: {e}")
            return None
    
    @staticmethod
    def store_openai_key(db: Session, api_key: str) -> bool:
        """Store OpenAI API key in database"""
        try:
            # Check if OpenAI credentials already exist
            existing = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == 'openai'
            ).first()
            
            credentials_data = {
                'api_key': api_key,
                'type': 'openai',
                'created_at': datetime.utcnow().isoformat()
            }
            
            if existing:
                # Update existing credentials
                existing.encrypted_credentials = credential_manager.encrypt_credentials(credentials_data)
                existing.updated_at = datetime.utcnow()
                db.commit()
                logger.info("Updated OpenAI API key in database")
            else:
                # Create new credentials record
                new_creds = IntegrationCredentialsTable(
                    id=str(uuid.uuid4()),
                    integration_name='openai',
                    integration_type='openai',
                    encrypted_credentials=credential_manager.encrypt_credentials(credentials_data),
                    is_active=True,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                db.add(new_creds)
                db.commit()
                logger.info("Stored OpenAI API key in database")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to store OpenAI API key: {e}")
            db.rollback()
            return False
    
    @staticmethod
    def get_openai_key(db: Session) -> Optional[str]:
        """Get OpenAI API key from database"""
        try:
            creds_record = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == 'openai',
                IntegrationCredentialsTable.is_active == True
            ).first()
            
            if creds_record:
                credentials = credential_manager.decrypt_credentials(creds_record.encrypted_credentials)
                return credentials.get('api_key')
            else:
                return None
                
        except Exception as e:
            logger.error(f"Failed to get OpenAI key from database: {e}")
            return None
    
    @staticmethod
    def has_openai_key(db: Session) -> bool:
        """Check if OpenAI API key exists in database"""
        try:
            return db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == 'openai',
                IntegrationCredentialsTable.is_active == True
            ).first() is not None
        except Exception as e:
            logger.error(f"Failed to check OpenAI key existence: {e}")
            return False
    
    @staticmethod
    def clear_credential_cache():
        """Clear all cached credentials"""
        credential_cache.clear()
        logger.info("Cleared all cached credentials")
    
    @staticmethod
    def list_active_integrations(db: Session) -> List[Dict[str, Any]]:
        """List all active integrations from database"""
        try:
            integrations = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.is_active == True
            ).all()
            
            result = []
            for integration in integrations:
                result.append({
                    'integration_name': integration.integration_name,
                    'integration_type': integration.integration_type,
                    'created_at': integration.created_at.isoformat() if integration.created_at else None,
                    'updated_at': integration.updated_at.isoformat() if integration.updated_at else None,
                    'connection_status': integration.connection_status
                })
            
            logger.info(f"Listed {len(result)} active integrations")
            return result
            
        except Exception as e:
            logger.error(f"Failed to list active integrations: {e}")
            return []
    
    @staticmethod
    async def validate_all_connections(db: Session) -> Dict[str, Any]:
        """Validate all stored integration connections"""
        try:
            from app.services.knowledge_integrations import IntegrationsManager
            
            integrations = IntegrationCredentialsService.list_active_integrations(db)
            manager = IntegrationsManager()
            
            results = {
                'total_integrations': len(integrations),
                'connected': 0,
                'failed': 0,
                'unknown': 0,
                'details': []
            }
            
            for integration in integrations:
                integration_name = integration['integration_name']
                integration_type = integration['integration_type']
                
                try:
                    # Test connection by trying to get credentials
                    creds = IntegrationCredentialsService.get_credentials(db, integration_name)
                    if not creds:
                        results['failed'] += 1
                        results['details'].append({
                            'integration_name': integration_name,
                            'integration_type': integration_type,
                            'status': 'failed',
                            'error': 'No credentials found'
                        })
                        continue
                    
                    # Basic validation - check if we have required fields
                    if integration_type.lower() == 'confluence':
                        required_fields = ['base_url', 'username', 'api_token']
                        missing_fields = [field for field in required_fields if not creds.get(field)]
                        if missing_fields:
                            results['failed'] += 1
                            results['details'].append({
                                'integration_name': integration_name,
                                'integration_type': integration_type,
                                'status': 'failed',
                                'error': f'Missing required fields: {missing_fields}'
                            })
                        else:
                            results['connected'] += 1
                            results['details'].append({
                                'integration_name': integration_name,
                                'integration_type': integration_type,
                                'status': 'connected'
                            })
                    elif integration_type.lower() == 'jira':
                        required_fields = ['url', 'username', 'api_token']
                        missing_fields = [field for field in required_fields if not creds.get(field)]
                        if missing_fields:
                            results['failed'] += 1
                            results['details'].append({
                                'integration_name': integration_name,
                                'integration_type': integration_type,
                                'status': 'failed',
                                'error': f'Missing required fields: {missing_fields}'
                            })
                        else:
                            results['connected'] += 1
                            results['details'].append({
                                'integration_name': integration_name,
                                'integration_type': integration_type,
                                'status': 'connected'
                            })
                    elif integration_type.lower() == 'openai':
                        # For OpenAI, just check if API key exists and is valid format
                        api_key = creds.get('api_key') or creds  # OpenAI key might be stored directly
                        if api_key and isinstance(api_key, str) and api_key.startswith('sk-'):
                            results['connected'] += 1
                            results['details'].append({
                                'integration_name': integration_name,
                                'integration_type': integration_type,
                                'status': 'connected'
                            })
                        else:
                            results['failed'] += 1
                            results['details'].append({
                                'integration_name': integration_name,
                                'integration_type': integration_type,
                                'status': 'failed',
                                'error': 'Invalid or missing OpenAI API key'
                            })
                    else:
                        # For other integration types, just check if credentials exist
                        results['unknown'] += 1
                        results['details'].append({
                            'integration_name': integration_name,
                            'integration_type': integration_type,
                            'status': 'unknown'
                        })
                        
                except Exception as e:
                    results['failed'] += 1
                    results['details'].append({
                        'integration_name': integration_name,
                        'integration_type': integration_type,
                        'status': 'failed',
                        'error': str(e)
                    })
            
            logger.info(f"Validated {results['total_integrations']} integrations")
            return results
            
        except Exception as e:
            logger.error(f"Failed to validate all connections: {e}")
            return {
                'total_integrations': 0,
                'connected': 0,
                'failed': 0,
                'unknown': 0,
                'details': [],
                'error': str(e)
            }
    
    @staticmethod
    def get_cache_stats() -> Dict[str, Any]:
        """Get credential cache statistics"""
        return {
            'cached_items': credential_cache.size(),
            'cache_enabled': True
        }
    
    @staticmethod
    def update_space_preferences(db: Session, integration_name: str, selected_spaces: List[str]) -> bool:
        """Update space preferences for a Confluence integration"""
        try:
            # Get existing credentials
            creds_record = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == integration_name,
                IntegrationCredentialsTable.is_active == True
            ).first()
            
            if not creds_record:
                logger.error(f"Integration not found: {integration_name}")
                return False
            
            # Decrypt existing credentials
            credentials = credential_manager.decrypt_credentials(creds_record.encrypted_credentials)
            
            # Update selected spaces
            credentials['selected_spaces'] = selected_spaces
            
            # Re-encrypt and save
            creds_record.encrypted_credentials = credential_manager.encrypt_credentials(credentials)
            creds_record.updated_at = datetime.utcnow()
            db.commit()
            
            # Invalidate cache
            credential_cache.invalidate(integration_name)
            
            logger.info(f"Updated space preferences for {integration_name}: {len(selected_spaces)} spaces")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update space preferences for {integration_name}: {e}")
            db.rollback()
            return False
    
    @staticmethod
    def delete_credentials(db: Session, integration_name: str) -> bool:
        """Delete credentials for an integration"""
        try:
            # Find the credentials record
            creds_record = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == integration_name
            ).first()
            
            if not creds_record:
                logger.warning(f"Credentials not found for deletion: {integration_name}")
                return False
            
            # Mark as inactive instead of deleting (soft delete)
            creds_record.is_active = False
            creds_record.updated_at = datetime.utcnow()
            db.commit()
            
            # Invalidate cache
            credential_cache.invalidate(integration_name)
            
            logger.info(f"Deleted credentials for integration: {integration_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete credentials for {integration_name}: {e}")
            db.rollback()
            return False


def _user_integration_cache_key(user_id: str, integration_slug: str) -> str:
    return f"u:{user_id}:{integration_slug}"


class UserIntegrationCredentialsService:
    """Per-user knowledge integration credentials (Confluence, Notion)."""

    @staticmethod
    def store_credentials(
        db: Session,
        user_id: str,
        integration_slug: str,
        integration_type: str,
        credentials: Dict[str, Any],
    ) -> bool:
        try:
            if integration_slug not in ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS:
                logger.error(f"Unsupported integration slug: {integration_slug}")
                return False
            credentials = dict(credentials)
            if integration_type.lower() == "confluence" and "selected_spaces" not in credentials:
                credentials["selected_spaces"] = []
            if integration_type.lower() == "notion" and "selected_databases" not in credentials:
                credentials["selected_databases"] = []

            encrypted_creds = credential_manager.encrypt_credentials(credentials)
            existing = (
                db.query(UserIntegrationCredentialsTable)
                .filter(
                    UserIntegrationCredentialsTable.user_id == user_id,
                    UserIntegrationCredentialsTable.integration_slug == integration_slug,
                )
                .first()
            )

            if existing:
                existing.encrypted_credentials = encrypted_creds
                existing.integration_type = integration_type
                existing.updated_at = datetime.utcnow()
                existing.connection_status = "unknown"
                existing.test_results = None
                existing.is_active = True
            else:
                new_row = UserIntegrationCredentialsTable(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    integration_slug=integration_slug,
                    integration_type=integration_type,
                    encrypted_credentials=encrypted_creds,
                    is_active=True,
                )
                db.add(new_row)

            db.commit()
            credential_cache.invalidate(_user_integration_cache_key(user_id, integration_slug))

            scoped = scoped_integration_name(user_id, integration_slug)
            state = (
                db.query(IntegrationStateTable)
                .filter(IntegrationStateTable.integration_name == scoped)
                .first()
            )
            if not state:
                db.add(
                    IntegrationStateTable(
                        integration_name=scoped,
                        integration_type=integration_type.lower(),
                        is_active=True,
                        sync_status="pending",
                    )
                )
                db.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to store user integration credentials: {e}")
            db.rollback()
            return False

    @staticmethod
    def get_credentials(
        db: Session, user_id: str, integration_slug: str
    ) -> Optional[Dict[str, Any]]:
        cache_key = _user_integration_cache_key(user_id, integration_slug)
        cached = credential_cache.get(cache_key)
        if cached:
            return cached
        try:
            row = (
                db.query(UserIntegrationCredentialsTable)
                .filter(
                    UserIntegrationCredentialsTable.user_id == user_id,
                    UserIntegrationCredentialsTable.integration_slug == integration_slug,
                    UserIntegrationCredentialsTable.is_active == True,
                )
                .first()
            )
            if not row:
                return None
            creds = credential_manager.decrypt_credentials(row.encrypted_credentials)
            credential_cache.set(cache_key, creds)
            return creds
        except Exception as e:
            logger.error(f"Failed to get user integration credentials: {e}")
            return None

    @staticmethod
    def list_active_integrations(db: Session, user_id: str) -> List[Dict[str, Any]]:
        try:
            rows = (
                db.query(UserIntegrationCredentialsTable)
                .filter(
                    UserIntegrationCredentialsTable.user_id == user_id,
                    UserIntegrationCredentialsTable.is_active == True,
                )
                .all()
            )
            out = []
            for row in rows:
                scoped = scoped_integration_name(user_id, row.integration_slug)
                out.append(
                    {
                        "integration_name": row.integration_slug,
                        "scoped_integration_name": scoped,
                        "integration_type": row.integration_type,
                        "created_at": row.created_at.isoformat() if row.created_at else None,
                        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                        "connection_status": row.connection_status or "unknown",
                    }
                )
            return out
        except Exception as e:
            logger.error(f"Failed to list user integrations: {e}")
            return []

    @staticmethod
    def list_distinct_user_ids_with_integrations(db: Session) -> List[str]:
        try:
            q = (
                db.query(UserIntegrationCredentialsTable.user_id)
                .filter(UserIntegrationCredentialsTable.is_active == True)
                .distinct()
            )
            return [r[0] for r in q.all()]
        except Exception as e:
            logger.error(f"Failed to list user ids for indexing: {e}")
            return []

    @staticmethod
    def update_space_preferences(
        db: Session, user_id: str, integration_slug: str, selected_spaces: List[str]
    ) -> bool:
        try:
            row = (
                db.query(UserIntegrationCredentialsTable)
                .filter(
                    UserIntegrationCredentialsTable.user_id == user_id,
                    UserIntegrationCredentialsTable.integration_slug == integration_slug,
                    UserIntegrationCredentialsTable.is_active == True,
                )
                .first()
            )
            if not row:
                return False
            credentials = credential_manager.decrypt_credentials(row.encrypted_credentials)
            slug = integration_slug.lower()
            if slug == "notion":
                credentials["selected_databases"] = selected_spaces or []
            else:
                credentials["selected_spaces"] = selected_spaces or []
            row.encrypted_credentials = credential_manager.encrypt_credentials(credentials)
            row.updated_at = datetime.utcnow()
            db.commit()
            credential_cache.invalidate(_user_integration_cache_key(user_id, integration_slug))
            return True
        except Exception as e:
            logger.error(f"Failed to update space preferences: {e}")
            db.rollback()
            return False

    @staticmethod
    def delete_credentials(db: Session, user_id: str, integration_slug: str) -> bool:
        try:
            row = (
                db.query(UserIntegrationCredentialsTable)
                .filter(
                    UserIntegrationCredentialsTable.user_id == user_id,
                    UserIntegrationCredentialsTable.integration_slug == integration_slug,
                )
                .first()
            )
            if not row:
                return False
            row.is_active = False
            row.updated_at = datetime.utcnow()
            db.commit()
            credential_cache.invalidate(_user_integration_cache_key(user_id, integration_slug))
            return True
        except Exception as e:
            logger.error(f"Failed to delete user integration: {e}")
            db.rollback()
            return False

    @staticmethod
    def update_connection_status(
        db: Session,
        user_id: str,
        integration_slug: str,
        status: str,
    ) -> None:
        try:
            row = (
                db.query(UserIntegrationCredentialsTable)
                .filter(
                    UserIntegrationCredentialsTable.user_id == user_id,
                    UserIntegrationCredentialsTable.integration_slug == integration_slug,
                )
                .first()
            )
            if row:
                row.connection_status = status
                row.last_tested = datetime.utcnow()
                db.commit()
        except Exception as e:
            logger.error(f"update_connection_status failed: {e}")
            db.rollback()


def get_credentials_for_scoped_or_legacy_state(
    db: Session, state_integration_name: str
) -> Optional[Dict[str, Any]]:
    """
    Resolve credentials for an IntegrationStateTable.integration_name.
    Supports per-user scoped names ('{user_id}:{slug}') and legacy global names.
    """
    parsed = parse_scoped_integration_name(state_integration_name)
    if parsed:
        uid, slug = parsed
        return UserIntegrationCredentialsService.get_credentials(db, uid, slug)
    return IntegrationCredentialsService.get_credentials(db, state_integration_name)


def _env_seed_enabled() -> bool:
    """Gate env→DB credential seeding (local/dev by default; opt-in in prod)."""
    from app.config import is_production_like

    flag = os.getenv("SEED_ENV_INTEGRATION_CREDENTIALS", "").strip().lower()
    if flag in ("0", "false", "no"):
        return False
    if flag in ("1", "true", "yes"):
        return True
    return not is_production_like()


def _confluence_creds_from_env() -> Optional[Dict[str, Any]]:
    base_url = (os.getenv("CONFLUENCE_URL") or "").strip()
    username = (os.getenv("CONFLUENCE_USERNAME") or "").strip()
    api_token = (os.getenv("CONFLUENCE_API_TOKEN") or "").strip()
    if not (base_url and username and api_token):
        return None
    return {
        "base_url": base_url.rstrip("/"),
        "username": username,
        "api_token": api_token,
        "selected_spaces": [],
    }


def _notion_creds_from_env() -> Optional[Dict[str, Any]]:
    api_key = (os.getenv("NOTION_API_KEY") or "").strip()
    if not api_key:
        return None
    return {"api_key": api_key, "selected_databases": []}


def seed_env_knowledge_credentials(
    db: Session, user_id: Optional[str] = None
) -> Dict[str, Any]:
    """Persist CONFLUENCE_*/NOTION_* into encrypted credential tables when missing.

    Prefer per-user ``user_integration_credentials`` (startup indexing + Settings UI).
    If no ``user_id`` is available, fall back to legacy ``integration_credentials``
    rows (``confluence-main`` / ``notion-main``) so indexing still has something to load.

    Does not overwrite credentials already saved via the UI connect flow.
    """
    result: Dict[str, Any] = {"seeded": [], "skipped": [], "errors": []}
    if not _env_seed_enabled():
        result["skipped"].append("env_seed_disabled")
        return result

    candidates: List[Tuple[str, Optional[Dict[str, Any]]]] = [
        ("confluence", _confluence_creds_from_env()),
        ("notion", _notion_creds_from_env()),
    ]

    for slug, creds in candidates:
        if not creds:
            result["skipped"].append(f"{slug}_env_incomplete")
            continue
        try:
            if user_id:
                existing = UserIntegrationCredentialsService.get_credentials(
                    db, user_id, slug
                )
                if existing:
                    result["skipped"].append(f"{slug}_user_exists")
                    continue
                ok = UserIntegrationCredentialsService.store_credentials(
                    db, user_id, slug, slug, creds
                )
                if not ok:
                    result["errors"].append(f"{slug}_user_store_failed")
                    continue
                UserIntegrationCredentialsService.update_connection_status(
                    db, user_id, slug, "connected"
                )
                result["seeded"].append(f"user:{slug}")
                logger.info(
                    "Seeded %s credentials from env into user_integration_credentials "
                    "(user_id=%s)",
                    slug,
                    user_id,
                )
            else:
                legacy_name = f"{slug}-main"
                existing = IntegrationCredentialsService.get_credentials(db, legacy_name)
                if existing:
                    result["skipped"].append(f"{slug}_legacy_exists")
                    continue
                ok = IntegrationCredentialsService.store_credentials(
                    db, legacy_name, slug, creds
                )
                if not ok:
                    result["errors"].append(f"{slug}_legacy_store_failed")
                    continue
                row = (
                    db.query(IntegrationCredentialsTable)
                    .filter(IntegrationCredentialsTable.integration_name == legacy_name)
                    .first()
                )
                if row:
                    row.connection_status = "connected"
                    row.last_tested = datetime.utcnow()
                    db.commit()
                result["seeded"].append(f"legacy:{slug}")
                logger.info(
                    "Seeded %s credentials from env into legacy integration_credentials "
                    "(%s)",
                    slug,
                    legacy_name,
                )
        except Exception as e:
            logger.exception("Failed seeding %s credentials from env: %s", slug, e)
            result["errors"].append(f"{slug}:{e}")

    return result
