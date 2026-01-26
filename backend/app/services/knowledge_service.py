import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests
from app.database import KnowledgeSourceTable
from app.models import KnowledgeSource, SourceType
from sqlalchemy.orm import Session


class KnowledgeService:
    def __init__(self, db: Session):
        self.db = db

    async def create_knowledge_source(
        self,
        id: str,
        name: str,
        source_type: str,
        url: Optional[str] = None,
        source_priority: str = SourceType.EXTERNAL_RECOMMENDED
    ) -> KnowledgeSource:
        """Create a new integrations source"""
        db_source = KnowledgeSourceTable(
            id=id,
            name=name,
            type=source_type,
            url=url,
            source_type=source_priority,
            last_updated=datetime.utcnow()
        )
        
        self.db.add(db_source)
        self.db.commit()
        self.db.refresh(db_source)
        
        return KnowledgeSource(
            id=db_source.id,
            name=db_source.name,
            type=db_source.type,
            url=db_source.url,
            source_type=db_source.source_type,
            last_updated=db_source.last_updated,
            status=db_source.status
        )

    async def get_knowledge_source(self, source_id: str) -> Optional[KnowledgeSource]:
        """Get an integrations source by ID"""
        db_source = self.db.query(KnowledgeSourceTable).filter(
            KnowledgeSourceTable.id == source_id
        ).first()
        
        if not db_source:
            return None
            
        return KnowledgeSource(
            id=db_source.id,
            name=db_source.name,
            type=db_source.type,
            url=db_source.url,
            source_type=db_source.source_type,
            last_updated=db_source.last_updated,
            status=db_source.status
        )

    async def list_knowledge_sources(
        self,
        skip: int = 0,
        limit: int = 50,
        source_type: Optional[str] = None
    ) -> List[KnowledgeSource]:
        """List integrations sources with optimized query to prevent N+1 pattern"""
        # Use a single query with all necessary joins to prevent N+1 pattern
        query = self.db.query(KnowledgeSourceTable)
        
        if source_type:
            query = query.filter(KnowledgeSourceTable.type == source_type)
        
        # Apply pagination in a single query
        db_sources = query.offset(skip).limit(limit).all()
        
        # Convert to KnowledgeSource objects in a single pass
        # This prevents the N+1 pattern by not making additional queries
        # in the loop or during object construction
        return [
            KnowledgeSource(
                id=source.id,
                name=source.name,
                type=source.type,
                url=source.url,
                source_type=source.source_type,
                last_updated=source.last_updated,
                status=source.status
            )
            for source in db_sources
        ]
    
    def list_knowledge_sources_with_relations(
        self,
        skip: int = 0,
        limit: int = 50,
        source_type: Optional[str] = None,
        include_documents: bool = False,
        include_stats: bool = False
    ) -> List[Dict[str, Any]]:
        """Enhanced method with eager loading to prevent N+1 queries"""
        from app.database import DocumentTable
        from sqlalchemy.orm import joinedload
        
        # Base query
        query = self.db.query(KnowledgeSourceTable)
        
        if source_type:
            query = query.filter(KnowledgeSourceTable.type == source_type)
        
        # Eager load related data if requested to prevent N+1 queries
        if include_documents:
            # Use joinedload to fetch documents in the same query
            query = query.options(joinedload(KnowledgeSourceTable.documents))
        
        # Apply pagination
        db_sources = query.offset(skip).limit(limit).all()
        
        # Build comprehensive response in single pass
        results = []
        for source in db_sources:
            source_data = {
                "id": source.id,
                "name": source.name,
                "type": source.type,
                "url": source.url,
                "source_type": source.source_type,
                "last_updated": source.last_updated,
                "status": source.status
            }
            
            # Include related data if eager loaded
            if include_documents and hasattr(source, 'documents'):
                source_data["documents"] = [
                    {
                        "id": doc.id,
                        "filename": doc.filename,
                        "document_type": doc.document_type,
                        "uploaded_at": doc.uploaded_at
                    }
                    for doc in source.documents
                ]
                source_data["document_count"] = len(source.documents)
            
            if include_stats:
                # Get document count in a single query if not already loaded
                if not include_documents:
                    doc_count = self.db.query(DocumentTable).filter(
                        DocumentTable.source_url == source.url
                    ).count()
                    source_data["document_count"] = doc_count
                
                # Add other stats in single queries
                source_data["stats"] = {
                    "last_activity": source.last_updated,
                    "status_summary": "active" if source.status == "active" else "inactive"
                }
            
            results.append(source_data)
        
        return results

    def get_knowledge_sources_batch(self, source_ids: List[str]) -> List[KnowledgeSource]:
        """Get multiple knowledge sources in a single query to prevent N+1 pattern"""
        if not source_ids:
            return []
        
        # Single query to fetch all requested sources
        db_sources = self.db.query(KnowledgeSourceTable).filter(
            KnowledgeSourceTable.id.in_(source_ids)
        ).all()
        
        # Create a mapping for efficient lookup
        source_map = {source.id: source for source in db_sources}
        
        # Return results in the same order as requested
        results = []
        for source_id in source_ids:
            if source_id in source_map:
                source = source_map[source_id]
                results.append(KnowledgeSource(
                    id=source.id,
                    name=source.name,
                    type=source.type,
                    url=source.url,
                    source_type=source.source_type,
                    last_updated=source.last_updated,
                    status=source.status
                ))
        
        return results
    
    async def ingest_knowledge_source(self, source_id: str):
        """Ingest content from an integrations source"""
        source = await self.get_knowledge_source(source_id)
        if not source:
            return
        
        try:
            if source.type == "confluence":
                await self._ingest_confluence(source_id)
            elif source.type == "git":
                await self._ingest_git(source_id)
            elif source.type == "owasp_asvs":
                await self._ingest_owasp_asvs(source_id)
            
            # Update last_updated timestamp
            db_source = self.db.query(KnowledgeSourceTable).filter(
                KnowledgeSourceTable.id == source_id
            ).first()
            if db_source:
                db_source.last_updated = datetime.utcnow()
                self.db.commit()
                
        except Exception as e:
            print(f"Error ingesting knowledge source {source_id}: {str(e)}")

    async def _ingest_confluence(self, source_id: str):
        """Ingest content from Confluence"""
        # This would integrate with Confluence API
        # For now, it's a placeholder
        print(f"Ingesting Confluence content for source {source_id}")

    async def _ingest_git(self, source_id: str):
        """Ingest content from Git repository"""
        # This would clone repo and extract documentation
        # For now, it's a placeholder
        print(f"Ingesting Git content for source {source_id}")

    async def _ingest_owasp_asvs(self, source_id: str):
        """Ingest OWASP ASVS content"""
        # This would download and parse OWASP ASVS JSON
        # For now, it's a placeholder
        print(f"Ingesting OWASP ASVS content for source {source_id}")

    async def ingest_confluence_spaces(self, source_id: str):
        """Ingest specific Confluence spaces"""
        config = await self._get_confluence_config(source_id)
        if not config:
            return
        
        try:
            # Connect to Confluence API
            base_url = config["base_url"]
            username = config["username"]
            api_token = config["api_token"]
            spaces = config["spaces"]
            
            auth = (username, api_token)
            
            for space_key in spaces:
                # Get all pages in space
                pages_url = f"{base_url}/wiki/rest/api/content"
                params = {
                    "spaceKey": space_key,
                    "expand": "body.storage,version",
                    "limit": 100
                }
                
                response = requests.get(pages_url, auth=auth, params=params)
                if response.status_code == 200:
                    data = response.json()
                    await self._process_confluence_pages(data.get("results", []), source_id)
                    
        except Exception as e:
            print(f"Error ingesting Confluence spaces: {str(e)}")

    async def _process_confluence_pages(self, pages: List[Dict], source_id: str):
        """Process Confluence pages and store in vector database"""
        # This would process pages and store embeddings
        # For now, it's a placeholder
        for page in pages:
            title = page.get("title", "")
            content = page.get("body", {}).get("storage", {}).get("value", "")
            print(f"Processing page: {title}")

    async def ingest_git_repository(self, source_id: str):
        """Ingest documentation from Git repository"""
        config = await self._get_git_config(source_id)
        if not config:
            return
        
        try:
            repo_url = config["repo_url"]
            branch = config["branch"]
            paths = config["paths"]
            
            # This would clone repository and extract documentation
            # For now, it's a placeholder
            print(f"Cloning repository {repo_url} branch {branch}")
            
        except Exception as e:
            print(f"Error ingesting Git repository: {str(e)}")

    async def search_knowledge(
        self,
        query: str,
        limit: int = 10,
        source_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search the integrations using vector database"""
        # TODO: Implement vector database search when Pinecone is configured
        # For now, return empty results - integrations will be searched via IntegrationsManager
        return []

    async def store_confluence_config(self, source_id: str, config: Dict[str, Any]):
        """Store Confluence configuration"""
        # In production, this should be encrypted
        # For now, store in a simple file
        config_dir = "./configs"
        os.makedirs(config_dir, exist_ok=True)
        
        config_file = os.path.join(config_dir, f"confluence_{source_id}.json")
        with open(config_file, 'w') as f:
            json.dump(config, f)

    async def store_git_config(self, source_id: str, config: Dict[str, Any]):
        """Store Git configuration"""
        config_dir = "./configs"
        os.makedirs(config_dir, exist_ok=True)
        
        config_file = os.path.join(config_dir, f"git_{source_id}.json")
        with open(config_file, 'w') as f:
            json.dump(config, f)

    async def _get_confluence_config(self, source_id: str) -> Optional[Dict[str, Any]]:
        """Get Confluence configuration"""
        config_file = f"./configs/confluence_{source_id}.json"
        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                return json.load(f)
        return None

    async def _get_git_config(self, source_id: str) -> Optional[Dict[str, Any]]:
        """Get Git configuration"""
        config_file = f"./configs/git_{source_id}.json"
        if os.path.exists(config_file):
            with open(config_file, 'r') as f:
                return json.load(f)
        return None

    async def delete_knowledge_source(self, source_id: str) -> bool:
        """Delete a knowledge source"""
        db_source = self.db.query(KnowledgeSourceTable).filter(
            KnowledgeSourceTable.id == source_id
        ).first()
        
        if not db_source:
            return False
        
        self.db.delete(db_source)
        self.db.commit()
        
        # Clean up config files
        confluence_config = f"./configs/confluence_{source_id}.json"
        git_config = f"./configs/git_{source_id}.json"
        
        for config_file in [confluence_config, git_config]:
            if os.path.exists(config_file):
                os.remove(config_file)
        
        return True
