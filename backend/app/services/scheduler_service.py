"""
Periodic scheduler service for knowledgebase synchronization.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from app.database import get_db
from app.services.vector_service import VectorService
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

class SchedulerService:
    """Service for managing periodic tasks like knowledgebase synchronization."""
    
    def __init__(self):
        self.is_running = False
        self.sync_task: Optional[asyncio.Task] = None
        self.sync_interval_minutes = int(os.getenv('KNOWLEDGE_SYNC_INTERVAL_MINUTES', '15'))
        self.vector_service: Optional[VectorService] = None
        
    async def start(self):
        """Start the scheduler service."""
        if self.is_running:
            logger.warning("Scheduler service is already running")
            return
            
        logger.info(f"🕐 Starting scheduler service with {self.sync_interval_minutes} minute sync interval")
        
        # Vector service is now handled by the consolidated indexing service
        # No need to initialize it here
        
        self.is_running = True
        self.sync_task = asyncio.create_task(self._sync_loop())
        logger.info("✅ Scheduler service started successfully")
        
    async def stop(self):
        """Stop the scheduler service."""
        if not self.is_running:
            return
            
        logger.info("🛑 Stopping scheduler service...")
        self.is_running = False
        
        if self.sync_task:
            self.sync_task.cancel()
            try:
                await self.sync_task
            except asyncio.CancelledError:
                pass
                
        logger.info("✅ Scheduler service stopped")
        
    async def _sync_loop(self):
        """Main sync loop that runs periodically."""
        while self.is_running:
            try:
                logger.info("🔄 Starting periodic knowledgebase sync...")
                await self._perform_sync()
                logger.info("✅ Periodic sync completed successfully")
                
            except asyncio.CancelledError:
                logger.info("🛑 Sync loop cancelled")
                break
            except RuntimeError as e:
                # Critical failure - Pinecone not available
                logger.error(f"❌ Critical sync failure - stopping scheduler: {e}")
                # Stop the scheduler on critical failures
                self.is_running = False
                break
            except Exception as e:
                logger.error(f"❌ Error during periodic sync: {e}")
                # For non-critical errors, continue to next sync
                
            # Wait for the next sync interval only if still running
            if self.is_running:
                try:
                    await asyncio.sleep(self.sync_interval_minutes * 60)
                except asyncio.CancelledError:
                    break
                
    async def _perform_sync(self):
        """Perform the actual knowledgebase synchronization using consolidated indexing service."""
        try:
            # Use the consolidated indexing service
            from app.services.indexing_service import IndexingService

            # Perform periodic sync using shared logic
            sync_results = await IndexingService.perform_periodic_sync()
            
            # Convert results to expected format for knowledgebase metadata
            sync_stats = {
                'total_synced': sync_results['total_indexed'],
                'total_updated': sum(integration['updated_documents'] for integration in sync_results['processed_integrations']),
                'total_new': sum(integration['new_documents'] for integration in sync_results['processed_integrations']),
                'total_deleted': sum(integration['deleted_documents'] for integration in sync_results['processed_integrations']),
                'sync_errors': sync_results['errors'],
                'integration_count': sync_results['integration_count'],
                'storage_type': sync_results['storage_type']
            }
            
            # Get database session for metadata updates
            db_gen = get_db()
            db = next(db_gen)
            
            try:
                # Update knowledgebase metadata
                await self._update_knowledgebase_metadata(db, sync_stats)
                
                # Update last sync timestamp
                await self._update_last_sync_timestamp(db)
                
            finally:
                db.close()
                
        except RuntimeError as e:
            # Pinecone required but not available - critical failure
            error_msg = f"Critical sync failure: {e}"
            logger.error(error_msg)
            # Re-raise to stop the scheduler - this is a critical failure
            raise RuntimeError(error_msg)
        except Exception as e:
            logger.error(f"❌ Failed to perform sync: {e}")
            raise
            
    async def _update_knowledgebase_metadata(self, db: Session, sync_stats: Dict[str, Any]):
        """Update knowledgebase metadata with sync statistics."""
        try:
            import json

            from app.database import SystemSettingsTable

            # Store comprehensive sync statistics
            metadata = {
                'last_sync_stats': sync_stats,
                'sync_timestamp': datetime.utcnow().isoformat(),
                'total_documents_in_kb': await self._get_total_documents_count(db)
            }
            
            # Update or insert sync statistics
            setting = db.query(SystemSettingsTable).filter(
                SystemSettingsTable.setting_key == 'knowledgebase_metadata'
            ).first()
            
            if setting:
                setting.setting_value = json.dumps(metadata)
                setting.updated_at = datetime.utcnow()
            else:
                setting = SystemSettingsTable(
                    setting_key='knowledgebase_metadata',
                    setting_value=json.dumps(metadata),
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                db.add(setting)
            
            db.commit()
            logger.debug("   ✅ Knowledgebase metadata updated")
            
        except Exception as e:
            logger.error(f"   ⚠️ Failed to update knowledgebase metadata: {e}")
    
    async def _get_total_documents_count(self, db: Session) -> int:
        """Get total count of documents in the knowledgebase from Pinecone (exclusive)"""
        try:
            from app.services.vector_service import VectorService
            
            vector_service = VectorService()
            if not vector_service.enabled:
                logger.error("Pinecone vector service is required but not available")
                return 0
            
            # Get count from Pinecone (exclusive storage)
            stats = await vector_service.get_index_stats()
            return stats.get('total_vector_count', 0)
            
        except Exception as e:
            logger.error(f"Failed to get document count from Pinecone: {e}")
            return 0
    
    async def _update_last_sync_timestamp(self, db: Session):
        """Update the last sync timestamp in the database."""
        try:
            from app.database import SystemSettingsTable

            # Update or insert last sync timestamp
            setting = db.query(SystemSettingsTable).filter(
                SystemSettingsTable.setting_key == 'last_knowledge_sync'
            ).first()
            
            if setting:
                setting.setting_value = datetime.utcnow().isoformat()
                setting.updated_at = datetime.utcnow()
            else:
                setting = SystemSettingsTable(
                    setting_key='last_knowledge_sync',
                    setting_value=datetime.utcnow().isoformat(),
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                db.add(setting)
                
            db.commit()
            logger.debug("   ✅ Last sync timestamp updated")
            
        except Exception as e:
            logger.error(f"   ⚠️ Failed to update last sync timestamp: {e}")
            
    async def get_sync_status(self) -> Dict[str, Any]:
        """Get the current sync status."""
        try:
            db_gen = get_db()
            db = next(db_gen)
            
            try:
                import json

                from app.database import SystemSettingsTable

                # Get last sync timestamp
                setting = db.query(SystemSettingsTable).filter(
                    SystemSettingsTable.setting_key == 'last_knowledge_sync'
                ).first()
                
                last_sync = None
                if setting and setting.setting_value:
                    try:
                        last_sync = datetime.fromisoformat(setting.setting_value)
                    except ValueError:
                        last_sync = None
                
                # Get next sync time
                next_sync = None
                if last_sync:
                    next_sync = last_sync + timedelta(minutes=self.sync_interval_minutes)
                
                # Get knowledgebase metadata
                metadata_setting = db.query(SystemSettingsTable).filter(
                    SystemSettingsTable.setting_key == 'knowledgebase_metadata'
                ).first()
                
                kb_metadata = None
                last_sync_stats = None
                total_documents = 0
                
                if metadata_setting and metadata_setting.setting_value:
                    try:
                        kb_metadata = json.loads(metadata_setting.setting_value)
                        last_sync_stats = kb_metadata.get('last_sync_stats', {})
                        total_documents = kb_metadata.get('total_documents_in_kb', 0)
                    except (json.JSONDecodeError, KeyError):
                        pass
                
                return {
                    'is_running': self.is_running,
                    'sync_interval_minutes': self.sync_interval_minutes,
                    'last_sync': last_sync.isoformat() if last_sync else None,
                    'next_sync': next_sync.isoformat() if next_sync else None,
                    'time_until_next_sync': str(next_sync - datetime.utcnow()) if next_sync else None,
                    'knowledgebase_stats': {
                        'total_documents': total_documents,
                        'last_sync_stats': last_sync_stats,
                        'last_sync_metadata': kb_metadata
                    }
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"❌ Failed to get sync status: {e}")
            return {
                'is_running': self.is_running,
                'sync_interval_minutes': self.sync_interval_minutes,
                'last_sync': None,
                'next_sync': None,
                'time_until_next_sync': None,
                'knowledgebase_stats': {
                    'total_documents': 0,
                    'last_sync_stats': None,
                    'last_sync_metadata': None
                },
                'error': str(e)
            }

# Global scheduler instance
scheduler_service = SchedulerService()
