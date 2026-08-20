import uuid
from typing import List, Optional

from app.database import get_db
from app.models import KnowledgeSource, SourceType, User
from app.routers.auth import get_current_user
from app.services.knowledge_service import KnowledgeService
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

router = APIRouter()

@router.post("/sources", response_model=KnowledgeSource)
async def create_knowledge_source(
    name: str,
    source_type: str,
    url: Optional[str] = None,
    source_priority: str = SourceType.EXTERNAL_RECOMMENDED,
    background_tasks: BackgroundTasks = None,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Create a new integrations source
    """
    try:
        knowledge_service = KnowledgeService(db)
        source_id = str(uuid.uuid4())
        
        # Create integrations source
        source = await knowledge_service.create_knowledge_source(
            id=source_id,
            name=name,
            source_type=source_type,
            url=url,
            source_priority=source_priority
        )
        
        # Schedule ingestion in background
        if background_tasks:
            background_tasks.add_task(
                knowledge_service.ingest_knowledge_source,
                source_id
            )
        
        return source
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create integrations source: {str(e)}")

@router.get("/sources", response_model=List[KnowledgeSource])
async def list_knowledge_sources(
    skip: int = 0,
    limit: int = 50,
    source_type: Optional[str] = None,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    List integrations sources
    """
    try:
        knowledge_service = KnowledgeService(db)
        sources = await knowledge_service.list_knowledge_sources(skip, limit, source_type)
        return sources
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list integrations sources: {str(e)}")

@router.get("/sources/{source_id}", response_model=KnowledgeSource)
async def get_knowledge_source(
    source_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Get integrations source details
    """
    try:
        knowledge_service = KnowledgeService(db)
        source = await knowledge_service.get_knowledge_source(source_id)
        
        if not source:
            raise HTTPException(status_code=404, detail="Integrations source not found")
            
        return source
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get integrations source: {str(e)}")

@router.post("/sources/{source_id}/ingest")
async def ingest_knowledge_source(
    source_id: str,
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Manually trigger ingestion of an integrations source
    """
    try:
        knowledge_service = KnowledgeService(db)
        
        # Verify source exists
        source = await knowledge_service.get_knowledge_source(source_id)
        if not source:
            raise HTTPException(status_code=404, detail="Integrations source not found")
        
        # Schedule ingestion
        background_tasks.add_task(
            knowledge_service.ingest_knowledge_source,
            source_id
        )
        
        return {"message": "Ingestion started"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start ingestion: {str(e)}")

@router.delete("/sources/{source_id}")
async def delete_knowledge_source(
    source_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Delete an integrations source
    """
    try:
        knowledge_service = KnowledgeService(db)
        success = await knowledge_service.delete_knowledge_source(source_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Integrations source not found")
            
        return {"message": "Integrations source deleted successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete integrations source: {str(e)}")

@router.get("/search")
async def search_knowledge(
    query: str,
    limit: int = 10,
    source_type: Optional[str] = None,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Search integrations
    """
    try:
        knowledge_service = KnowledgeService(db)
        results = await knowledge_service.search_knowledge(query, limit, source_type)
        return {"results": results}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@router.post("/confluence/connect")
async def connect_confluence(
    base_url: str,
    username: str,
    api_token: str,
    spaces: List[str],
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Connect to Confluence and ingest specified spaces
    """
    try:
        knowledge_service = KnowledgeService(db)
        
        # Create Confluence integrations source
        source_id = str(uuid.uuid4())
        source = await knowledge_service.create_knowledge_source(
            id=source_id,
            name=f"Confluence - {', '.join(spaces)}",
            source_type="confluence",
            url=base_url,
            source_priority=SourceType.INTERNAL_MANDATORY
        )
        
        # Store connection details (in production, these should be encrypted)
        await knowledge_service.store_confluence_config(source_id, {
            "base_url": base_url,
            "username": username,
            "api_token": api_token,
            "spaces": spaces,
            "selected_spaces": spaces  # Store for space configuration
        })
        
        # Schedule ingestion
        background_tasks.add_task(
            knowledge_service.ingest_confluence_spaces,
            source_id
        )
        
        return {"message": "Confluence connection established", "source_id": source_id}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to connect to Confluence: {str(e)}")

@router.post("/git/connect")
async def connect_git_repository(
    repo_url: str,
    background_tasks: BackgroundTasks,
    branch: str = "main",
    paths: List[str] = None,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Connect to a Git repository and ingest documentation
    """
    try:
        knowledge_service = KnowledgeService(db)
        
        # Create Git knowledge source
        source_id = str(uuid.uuid4())
        source = await knowledge_service.create_knowledge_source(
            id=source_id,
            name=f"Git - {repo_url.split('/')[-1]}",
            source_type="git",
            url=repo_url,
            source_priority=SourceType.INTERNAL_MANDATORY
        )
        
        # Store connection details
        await knowledge_service.store_git_config(source_id, {
            "repo_url": repo_url,
            "branch": branch,
            "paths": paths or []
        })
        
        # Schedule ingestion
        background_tasks.add_task(
            knowledge_service.ingest_git_repository,
            source_id
        )
        
        return {"message": "Git repository connection established", "source_id": source_id}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to connect to Git repository: {str(e)}")
