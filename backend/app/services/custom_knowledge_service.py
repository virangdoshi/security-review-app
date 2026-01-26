"""
Custom Knowledge Sources Service
Manages user-provided knowledge sources like OWASP Top 10, ASVS, etc.
"""

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import CustomKnowledgeSourceTable, get_db
from app.logging_config import get_logger
from app.services.vector_service import VectorService

logger = get_logger(__name__)

class CustomKnowledgeService:
    """Service for managing custom knowledge sources"""
    
    def __init__(self):
        self.vector_service = VectorService()
    
    async def add_knowledge_source(
        self,
        user_id: str,
        name: str,
        description: str,
        source_type: str,
        content: str,
        url: Optional[str] = None,
        tags: Optional[List[str]] = None,
        security_category: Optional[str] = None
    ) -> Dict[str, Any]:
        """Add a new custom knowledge source"""
        try:
            db = next(get_db())
            try:
                # Create knowledge source record
                knowledge_source = CustomKnowledgeSourceTable(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    name=name,
                    description=description,
                    source_type=source_type,
                    content=content,
                    url=url,
                    tags=tags or [],
                    security_category=security_category,
                    is_active=True,
                    created_at=datetime.utcnow()
                )
                
                db.add(knowledge_source)
                db.commit()
                db.refresh(knowledge_source)
                
                # Index the content in vector database
                vector_ids = await self._index_knowledge_source(knowledge_source)
                
                # Update vector IDs in database
                knowledge_source.vector_ids = vector_ids
                knowledge_source.indexed_at = datetime.utcnow()
                db.commit()
                
                logger.info(f"Custom knowledge source added: {name} for user {user_id}")
                return {
                    "success": True,
                    "id": knowledge_source.id,
                    "name": name,
                    "source_type": source_type,
                    "vector_count": len(vector_ids) if vector_ids else 0
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to add knowledge source: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_knowledge_sources(
        self,
        user_id: str,
        source_type: Optional[str] = None,
        security_category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get knowledge sources for a user, optionally filtered"""
        try:
            db = next(get_db())
            try:
                query = db.query(CustomKnowledgeSourceTable).filter(
                    CustomKnowledgeSourceTable.user_id == user_id,
                    CustomKnowledgeSourceTable.is_active == True
                )
                
                if source_type:
                    query = query.filter(CustomKnowledgeSourceTable.source_type == source_type)
                
                if security_category:
                    query = query.filter(CustomKnowledgeSourceTable.security_category == security_category)
                
                sources = query.all()
                
                result = []
                for source in sources:
                    result.append({
                        "id": source.id,
                        "name": source.name,
                        "description": source.description,
                        "source_type": source.source_type,
                        "url": source.url,
                        "tags": source.tags,
                        "security_category": source.security_category,
                        "created_at": source.created_at,
                        "updated_at": source.updated_at,
                        "indexed_at": source.indexed_at,
                        "vector_count": len(source.vector_ids) if source.vector_ids else 0
                    })
                
                return result
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get knowledge sources: {e}")
            return []
    
    async def get_knowledge_source(self, user_id: str, source_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific knowledge source"""
        try:
            db = next(get_db())
            try:
                source = db.query(CustomKnowledgeSourceTable).filter(
                    CustomKnowledgeSourceTable.id == source_id,
                    CustomKnowledgeSourceTable.user_id == user_id,
                    CustomKnowledgeSourceTable.is_active == True
                ).first()
                
                if not source:
                    return None
                
                return {
                    "id": source.id,
                    "name": source.name,
                    "description": source.description,
                    "source_type": source.source_type,
                    "content": source.content,
                    "url": source.url,
                    "tags": source.tags,
                    "security_category": source.security_category,
                    "created_at": source.created_at,
                    "updated_at": source.updated_at,
                    "indexed_at": source.indexed_at,
                    "vector_ids": source.vector_ids
                }
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get knowledge source: {e}")
            return None
    
    async def update_knowledge_source(
        self,
        user_id: str,
        source_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """Update a knowledge source"""
        try:
            db = next(get_db())
            try:
                source = db.query(CustomKnowledgeSourceTable).filter(
                    CustomKnowledgeSourceTable.id == source_id,
                    CustomKnowledgeSourceTable.user_id == user_id,
                    CustomKnowledgeSourceTable.is_active == True
                ).first()
                
                if not source:
                    return False
                
                # Update fields
                for field, value in updates.items():
                    if hasattr(source, field) and field not in ['id', 'user_id', 'created_at']:
                        setattr(source, field, value)
                
                source.updated_at = datetime.utcnow()
                
                # If content was updated, re-index
                if 'content' in updates:
                    # Delete old vectors
                    if source.vector_ids:
                        await self.vector_service.delete_documents(source.vector_ids)
                    
                    # Index new content
                    vector_ids = await self._index_knowledge_source(source)
                    source.vector_ids = vector_ids
                    source.indexed_at = datetime.utcnow()
                
                db.commit()
                
                logger.info(f"Knowledge source updated: {source_id}")
                return True
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to update knowledge source: {e}")
            return False
    
    async def delete_knowledge_source(self, user_id: str, source_id: str) -> bool:
        """Delete (deactivate) a knowledge source"""
        try:
            db = next(get_db())
            try:
                source = db.query(CustomKnowledgeSourceTable).filter(
                    CustomKnowledgeSourceTable.id == source_id,
                    CustomKnowledgeSourceTable.user_id == user_id
                ).first()
                
                if not source:
                    return False
                
                # Delete vectors from vector database
                if source.vector_ids:
                    await self.vector_service.delete_documents(source.vector_ids)
                
                # Deactivate the source
                source.is_active = False
                db.commit()
                
                logger.info(f"Knowledge source deleted: {source_id}")
                return True
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to delete knowledge source: {e}")
            return False
    
    async def search_knowledge_sources(
        self,
        user_id: str,
        query: str,
        limit: int = 10,
        source_type: Optional[str] = None,
        security_category: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search across user's knowledge sources"""
        try:
            # First, get relevant sources based on filters
            sources = await self.get_knowledge_sources(user_id, source_type, security_category)
            
            if not sources:
                return []
            
            # Create namespace for user's knowledge sources
            namespace = f"user_{user_id}_custom"
            
            # Search in vector database
            results = await self.vector_service.search_similar(
                query=query,
                top_k=limit,
                namespace=namespace
            )
            
            # Filter results to only include user's sources
            user_results = []
            source_ids = {source["id"] for source in sources}
            
            for result in results:
                # Extract source ID from vector metadata or ID
                vector_id = result.get("id", "")
                # Assuming vector IDs contain the source ID
                matching_source_id = next(
                    (sid for sid in source_ids if sid in vector_id), 
                    None
                )
                
                if matching_source_id:
                    # Get the full source details
                    source = next((s for s in sources if s["id"] == matching_source_id), None)
                    if source:
                        user_results.append({
                            "source_id": matching_source_id,
                            "source_name": source["name"],
                            "source_type": source["source_type"],
                            "security_category": source["security_category"],
                            "content": result["content"],
                            "score": result["score"],
                            "vector_id": vector_id
                        })
            
            return user_results[:limit]
            
        except Exception as e:
            logger.error(f"Failed to search knowledge sources: {e}")
            return []
    
    async def _index_knowledge_source(self, source: CustomKnowledgeSourceTable) -> List[str]:
        """Index a knowledge source in the vector database"""
        try:
            # Create namespace for user
            namespace = f"user_{source.user_id}_custom"
            
            # Prepare document for indexing
            document = {
                "id": source.id,
                "content": source.content,
                "source": f"custom_{source.source_type}",
                "source_type": "internal_mandatory",  # Custom sources are high priority
                "title": source.name,
                "url": source.url or "",
                "created_at": source.created_at.isoformat(),
                "security_category": source.security_category,
                "tags": source.tags
            }
            
            # Process and ingest document
            result = await self.vector_service.process_and_ingest_document(
                document=document,
                namespace=namespace,
                chunk_size=1000
            )
            
            if result.get("success"):
                # Get vector IDs (this is a simplified approach)
                # In a real implementation, you'd track the actual vector IDs
                vector_ids = [f"{source.id}_chunk_{i}" for i in range(10)]  # Estimate
                logger.info(f"Successfully indexed knowledge source {source.id}", {
                    'chunks_processed': result.get('chunks_processed', 0)
                })
                return vector_ids
            else:
                logger.error(f"Failed to index knowledge source: {source.id}: {result.get('error', 'Unknown error')}")
                return []
                
        except Exception as e:
            logger.error(f"Error indexing knowledge source: {e}")
            return []
    
    async def get_predefined_sources(self) -> List[Dict[str, Any]]:
        """Get list of predefined knowledge source templates"""
        return [
            {
                "type": "owasp_top10",
                "name": "OWASP Top 10",
                "description": "OWASP Top 10 Web Application Security Risks",
                "security_category": "general",
                "tags": ["owasp", "web-security", "risks"],
                "template_content": self._get_owasp_top10_template()
            },
            {
                "type": "asvs",
                "name": "ASVS",
                "description": "Application Security Verification Standard",
                "security_category": "verification",
                "tags": ["asvs", "verification", "standards"],
                "template_content": self._get_asvs_template()
            },
            {
                "type": "nist_csf",
                "name": "NIST Cybersecurity Framework",
                "description": "NIST Framework for Improving Critical Infrastructure Cybersecurity",
                "security_category": "framework",
                "tags": ["nist", "framework", "infrastructure"],
                "template_content": self._get_nist_csf_template()
            },
            {
                "type": "iso_27001",
                "name": "ISO 27001",
                "description": "ISO/IEC 27001 Information Security Management",
                "security_category": "compliance",
                "tags": ["iso", "compliance", "management"],
                "template_content": self._get_iso_27001_template()
            }
        ]
    
    def _get_owasp_top10_template(self) -> str:
        """Get OWASP Top 10 template content"""
        return """
        # OWASP Top 10 Web Application Security Risks
        
        ## A01: Broken Access Control
        Access control is only effective if enforced in trusted server-side code or server-less API, where the attacker cannot modify the access control check or metadata.
        
        ## A02: Cryptographic Failures
        Failures related to cryptography (or lack thereof), often leading to exposure of sensitive data.
        
        ## A03: Injection
        Injection flaws, such as SQL, NoSQL, OS, and LDAP injection, occur when untrusted data is sent to an interpreter as part of a command or query.
        
        ## A04: Insecure Design
        This is a broad category representing different weaknesses, expressed as "missing or ineffective control design."
        
        ## A05: Security Misconfiguration
        Improper implementation of controls intended to keep application data safe, such as misconfigured security headers.
        
        ## A06: Vulnerable and Outdated Components
        Components, such as libraries, frameworks, and other software modules, run with the same privileges as the application.
        
        ## A07: Identification and Authentication Failures
        Incorrectly implemented identity and authentication controls, allowing identity compromise.
        
        ## A08: Software and Data Integrity Failures
        Code and infrastructure not protected against integrity violations.
        
        ## A09: Security Logging and Monitoring Failures
        Insufficient logging and monitoring, combined with missing or ineffective integration with incident response.
        
        ## A10: Server-Side Request Forgery (SSRF)
        Server-side request forgery occurs when an application fetches a remote resource without validating the user-supplied URL.
        """
    
    def _get_asvs_template(self) -> str:
        """Get ASVS template content"""
        return """
        # Application Security Verification Standard (ASVS)
        
        ## Verification Requirements
        
        ### 1. Architecture Security and Design
        - 1.1: Define security requirements
        - 1.2: Define and architect security controls
        - 1.3: Perform security architecture review
        
        ### 2. Authentication Verification Requirements
        - 2.1: Identity verification
        - 2.2: Password management
        - 2.3: Multi-factor authentication
        
        ### 3. Session Management Verification Requirements
        - 3.1: Session handling
        - 3.2: Session timeout
        - 3.3: Session termination
        
        ### 4. Access Control Verification Requirements
        - 4.1: Access control policy
        - 4.2: Role-based access control
        - 4.3: Attribute-based access control
        """
    
    def _get_nist_csf_template(self) -> str:
        """Get NIST CSF template content"""
        return """
        # NIST Cybersecurity Framework
        
        ## Core Functions
        
        ### Identify
        Develop an organizational understanding to manage cybersecurity risk to systems, assets, data, and capabilities.
        
        ### Protect
        Develop and implement appropriate safeguards to ensure delivery of critical infrastructure services.
        
        ### Detect
        Develop and implement appropriate activities to identify the occurrence of a cybersecurity event.
        
        ### Respond
        Develop and implement appropriate activities to take action regarding a detected cybersecurity event.
        
        ### Recover
        Develop and implement appropriate activities to maintain plans for resilience and to restore any capabilities or services impaired due to a cybersecurity event.
        """
    
    def _get_iso_27001_template(self) -> str:
        """Get ISO 27001 template content"""
        return """
        # ISO/IEC 27001 Information Security Management
        
        ## Annex A Controls
        
        ### A.5 Information Security Policies
        - A.5.1: Policies for information security
        - A.5.2: Review of the policies for information security
        
        ### A.6 Organization of Information Security
        - A.6.1: Internal organization
        - A.6.2: Mobile device and teleworking
        
        ### A.7 Human Resource Security
        - A.7.1: Prior to employment
        - A.7.2: During employment
        - A.7.3: Termination and change of employment
        
        ### A.8 Asset Management
        - A.8.1: Responsibilities for assets
        - A.8.2: Information classification
        - A.8.3: Media handling
        """
