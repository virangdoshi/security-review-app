"""
Router for scheduler management endpoints.
"""

import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter()

class KnowledgebaseStats(BaseModel):
    total_documents: int
    last_sync_stats: Optional[Dict[str, Any]]
    last_sync_metadata: Optional[Dict[str, Any]]

class SchedulerStatusResponse(BaseModel):
    is_running: bool
    sync_interval_minutes: int
    last_sync: Optional[str]
    next_sync: Optional[str]
    time_until_next_sync: Optional[str]
    knowledgebase_stats: KnowledgebaseStats
    error: Optional[str] = None

class SchedulerConfigRequest(BaseModel):
    sync_interval_minutes: int

@router.get("/scheduler/status", response_model=SchedulerStatusResponse)
async def get_scheduler_status():
    """Get the current scheduler status."""
    try:
        from app.services.scheduler_service import scheduler_service
        
        status = await scheduler_service.get_sync_status()
        return SchedulerStatusResponse(**status)
        
    except Exception as e:
        logger.error(f"❌ Failed to get scheduler status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get scheduler status: {str(e)}")

@router.post("/scheduler/start")
async def start_scheduler():
    """Start the scheduler service."""
    try:
        from app.services.scheduler_service import scheduler_service
        
        if scheduler_service.is_running:
            return {"message": "Scheduler is already running", "status": "already_running"}
        
        await scheduler_service.start()
        
        status = await scheduler_service.get_sync_status()
        return {
            "message": "Scheduler started successfully",
            "status": "started",
            "sync_interval_minutes": status['sync_interval_minutes'],
            "next_sync": status['next_sync']
        }
        
    except Exception as e:
        logger.error(f"❌ Failed to start scheduler: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to start scheduler: {str(e)}")

@router.post("/scheduler/stop")
async def stop_scheduler():
    """Stop the scheduler service."""
    try:
        from app.services.scheduler_service import scheduler_service
        
        if not scheduler_service.is_running:
            return {"message": "Scheduler is not running", "status": "already_stopped"}
        
        await scheduler_service.stop()
        
        return {
            "message": "Scheduler stopped successfully",
            "status": "stopped"
        }
        
    except Exception as e:
        logger.error(f"❌ Failed to stop scheduler: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to stop scheduler: {str(e)}")

@router.post("/scheduler/configure")
async def configure_scheduler(config: SchedulerConfigRequest):
    """Configure the scheduler service."""
    try:
        import os

        from app.services.scheduler_service import scheduler_service

        # Validate the interval
        if config.sync_interval_minutes < 1:
            raise HTTPException(status_code=400, detail="Sync interval must be at least 1 minute")
        
        if config.sync_interval_minutes > 1440:  # 24 hours max
            raise HTTPException(status_code=400, detail="Sync interval cannot exceed 1440 minutes (24 hours)")
        
        # Update the environment variable
        os.environ['KNOWLEDGE_SYNC_INTERVAL_MINUTES'] = str(config.sync_interval_minutes)
        
        # Update the service configuration
        was_running = scheduler_service.is_running
        
        # Restart the scheduler if it was running
        if was_running:
            await scheduler_service.stop()
            scheduler_service.sync_interval_minutes = config.sync_interval_minutes
            await scheduler_service.start()
        else:
            scheduler_service.sync_interval_minutes = config.sync_interval_minutes
        
        status = await scheduler_service.get_sync_status()
        
        return {
            "message": "Scheduler configured successfully",
            "sync_interval_minutes": config.sync_interval_minutes,
            "was_running": was_running,
            "is_running": status['is_running'],
            "next_sync": status['next_sync']
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Failed to configure scheduler: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to configure scheduler: {str(e)}")

@router.post("/scheduler/sync-now")
async def trigger_sync_now():
    """Trigger an immediate sync operation."""
    try:
        from app.services.scheduler_service import scheduler_service

        # Trigger a sync
        await scheduler_service._perform_sync()
        
        return {
            "message": "Sync triggered successfully",
            "timestamp": "sync_completed"
        }
        
    except Exception as e:
        logger.error(f"❌ Failed to trigger sync: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to trigger sync: {str(e)}")
