import base64
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import DocumentIndexTable, get_db
from app.logging_config import get_logger
from app.services.auto_analysis_service import AutoAnalysisService
from app.services.knowledge_integrations import (ConfluenceIntegration,
                                                 IntegrationsManager,
                                                 NotionIntegration,
                                                 SharePointIntegration)
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

logger = get_logger(__name__)

router = APIRouter()

class IntegrationCredentials(BaseModel):
    integration_type: str
    credentials: Dict[str, str]
    config: Optional[Dict[str, Any]] = None

class SearchRequest(BaseModel):
    query: str
    limit: int = 50
    integrations: Optional[List[str]] = None

class IntegrationStatus(BaseModel):
    name: str
    type: str
    status: str
    last_sync: Optional[datetime] = None
    document_count: int = 0

class FetchDocumentRequest(BaseModel):
    url: str

@router.get("/integrations/index-stats")
async def get_index_stats(db=Depends(get_db)):
    """Get index stats from Pinecone vector database (required)"""
    try:
        # Pinecone vector service is required
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
        try:
            # Get stats from Pinecone
            import asyncio
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            # Get index statistics from Pinecone (exclusive storage)
            stats = await vector_service.get_index_stats()
            
            return {
                "total_indexed_documents": stats.get("total_vector_count", 0),
                "per_integration": {},  # Integration stats now come from Pinecone namespaces
                "pinecone_stats": {
                    "dimension": stats.get("dimension", 0),
                    "index_fullness": stats.get("index_fullness", 0),
                    "total_vector_count": stats.get("total_vector_count", 0),
                    "namespace_vector_count": stats.get("total_vector_count", 0)
                },
                "storage_type": "pinecone_exclusive"
            }
            
        except Exception as pinecone_error:
            error_msg = f"Could not get Pinecone stats: {pinecone_error}"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get index stats: {str(e)}")

# Global integrations manager
integrations_manager = IntegrationsManager()


def _doc_index_row_to_result(row: DocumentIndexTable) -> Dict[str, Any]:
    metadata = row.document_metadata or {}
    # Maintain shape used by frontend components (id/title/content/source_type/source_url/tags)
    return {
        "id": row.source_document_id,
        "title": row.title,
        "content": metadata.get("content", ""),
        "source_type": metadata.get("source_type", row.integration_name),
        "source_url": metadata.get("source_url", ""),
        "last_modified": metadata.get("last_modified"),
        "tags": metadata.get("tags", []),
        "metadata": metadata,
    }


def _query_indexed_documents(
    query: str = "",
    limit: int = 50,
    integration_name: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Query indexed documents using Pinecone vector database (required)"""
    try:
        # Pinecone vector service is required
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        # Search using Pinecone
        import asyncio
        try:
            # Get current event loop or create new one
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
            
            # Perform vector search
            namespace = integration_name if integration_name else "default"
            results = loop.run_until_complete(
                vector_service.search_similar(query, top_k=limit, namespace=namespace)
            )
            
            # Convert Pinecone results to expected format
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "id": result.get("id"),
                    "title": result.get("title", ""),
                    "content": result.get("content", ""),
                    "source_type": result.get("source_type", "integration"),
                    "source_url": result.get("url", ""),
                    "last_modified": result.get("created_at", ""),
                    "tags": result.get("tags", []),
                    "metadata": {
                        "source": result.get("source", ""),
                        "score": result.get("score", 0.0)
                    }
                })
            
            return formatted_results[:limit]
            
        except Exception as e:
            error_msg = f"Pinecone search failed: {e}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
            
    except Exception as e:
        logger.error(f"Document query failed: {e}")
        raise

@router.get("/document-suggestions")
async def get_document_suggestions(query: str = "", limit: int = 10):
    """Get autocomplete suggestions for document search using Pinecone (required)"""
    try:
        if not query or len(query) < 2:
            return {"suggestions": []}

        # Pinecone vector service is required
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)

        # Use Pinecone for suggestions across all namespaces
        namespaces = ["default", "confluence-main", "documents", "url-fetches"]
        all_suggestions = []
        
        for namespace in namespaces:
            try:
                namespace_suggestions = await vector_service.search_similar(
                    query=query, 
                    top_k=limit,
                    namespace=namespace
                )
                all_suggestions.extend(namespace_suggestions)
            except Exception as ns_error:
                logger.debug(f"Failed to get suggestions from namespace {namespace}: {ns_error}")
                continue
        
        # Group chunks by document ID and keep the best scoring chunk for each document
        unique_suggestions = {}
        for doc in all_suggestions:
            chunk_id = doc.get("id", "")
            score = doc.get("score", 0)
            
            # Extract base document ID (remove chunk suffix)
            if "_chunk_" in chunk_id:
                base_doc_id = chunk_id.rsplit("_chunk_", 1)[0]
            else:
                base_doc_id = chunk_id
            
            # Keep the highest scoring chunk for each document
            if base_doc_id not in unique_suggestions or score > unique_suggestions[base_doc_id].get("score", 0):
                # Update the result to use base document ID
                doc_copy = doc.copy()
                doc_copy["id"] = base_doc_id
                unique_suggestions[base_doc_id] = doc_copy
        
        suggestions = list(unique_suggestions.values())
        
        # Extract titles for suggestions
        suggestion_titles = []
        for doc in suggestions:
            title = doc.get("title", "")
            if title and query.lower() in title.lower():
                suggestion_titles.append(title)
        
        return {"suggestions": suggestion_titles[:limit]}
        
    except Exception as e:
        logger.error(f"Failed to get document suggestions: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get suggestions: {str(e)}")

@router.options("/integrations/{integration_name}/connect")
async def connect_integration_options(integration_name: str):
    """Handle preflight requests for integration connection"""
    return JSONResponse(
        status_code=200,
        content={"message": "CORS preflight request successful"}
    )

@router.post("/integrations/{integration_name}/connect")
async def connect_integration(
    integration_name: str,
    credentials: IntegrationCredentials
):
    """Connect to an integrations connection"""
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info(f"Attempting to connect integration: {integration_name}")
    
    try:
        # Create integration based on type
        if credentials.integration_type == "confluence":
            base_url = credentials.config.get("base_url")
            integration = ConfluenceIntegration(base_url)
        elif credentials.integration_type == "notion":
            integration = NotionIntegration()
        elif credentials.integration_type == "sharepoint":
            site_url = credentials.config.get("site_url")
            integration = SharePointIntegration(site_url)
        else:
            raise HTTPException(status_code=400, detail="Unsupported integration type")
        
        # Authenticate
        success = await integration.authenticate(credentials.credentials)
        if not success:
            raise HTTPException(status_code=401, detail="Authentication failed")
        
        # Save credentials to database
        await _save_integration_credentials(integration_name, credentials)
        
        # Add to manager (this will also save state)
        await integrations_manager.add_integration(integration_name, integration)
        logger.info(f"Successfully added integration {integration_name} to manager")
        logger.info(f"Manager now contains: {list(integrations_manager.integrations.keys())}")
        
        return {"message": f"Successfully connected to {integration_name}"}
        
    except Exception as e:
        logger.error(f"Failed to connect integration {integration_name}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Connection failed: {str(e)}")

async def _save_integration_credentials(integration_name: str, credentials: IntegrationCredentials):
    """Save integration credentials to database"""
    try:
        db = next(get_db())
        try:
            from app.database import (IntegrationCredentialsTable,
                                      credential_manager)

            # Check if credentials already exist
            existing = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == integration_name
            ).first()
            
            # Encrypt credentials
            encrypted_creds = credential_manager.encrypt_credentials(credentials.credentials)
            
            if existing:
                # Update existing credentials
                existing.encrypted_credentials = encrypted_creds
                existing.integration_type = credentials.integration_type
                existing.updated_at = datetime.utcnow()
                existing.is_active = True
                existing.connection_status = "connected"
                existing.last_tested = datetime.utcnow()
            else:
                # Create new credentials record
                cred_record = IntegrationCredentialsTable(
                    id=str(uuid.uuid4()),
                    integration_name=integration_name,
                    integration_type=credentials.integration_type,
                    encrypted_credentials=encrypted_creds,
                    is_active=True,
                    connection_status="connected",
                    last_tested=datetime.utcnow()
                )
                db.add(cred_record)
            
            db.commit()
            logger.info(f"Saved credentials for integration: {integration_name}")
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to save credentials for {integration_name}: {e}")
        # Don't raise exception here, as the main connection already succeeded

@router.get("/")
async def list_integrations():
    """List all configured integrations with real document counts"""
    import logging
    logger = logging.getLogger(__name__)
    
    integrations = []
    
    # Get integrations from database state table instead of manager
    try:
        db = next(get_db())
        try:
            from app.database import (IntegrationCredentialsTable,
                                      IntegrationStateTable)

            # Get all active integrations from state table
            states = db.query(IntegrationStateTable).filter(
                IntegrationStateTable.is_active == True
            ).all()
            
            for state in states:
                # Get credentials for additional info
                cred = db.query(IntegrationCredentialsTable).filter(
                    IntegrationCredentialsTable.integration_name == state.integration_name
                ).first()
                
                integrations.append({
                    "integration_name": state.integration_name,
                    "integration_type": state.integration_type,
                    "is_active": state.is_active,
                    "document_count": state.document_count,
                    "last_sync": state.last_sync.isoformat() if state.last_sync else None,
                    "sync_status": state.sync_status,
                    "connection_status": cred.connection_status if cred else "unknown",
                    "last_connected": state.last_connected.isoformat() if state.last_connected else None
                })
                
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Failed to get integrations from database: {e}")
        # Fallback to empty list
    
    logger.info(f"Returning {len(integrations)} integrations: {[i['integration_name'] for i in integrations]}")
    return {"integrations": integrations}

@router.post("/search")
async def search_integrations(request: SearchRequest):
    """Search across all integrations using Pinecone vector database (required)"""
    try:
        # Pinecone vector service is required
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
        try:
            # Search across multiple namespaces where documents might be stored
            namespaces = ["default", "confluence-main", "documents", "url-fetches"]
            all_results = []
            
            for namespace in namespaces:
                try:
                    results = await vector_service.search_similar(
                        query=request.query, 
                        top_k=request.limit,
                        namespace=namespace
                    )
                    all_results.extend(results)
                except Exception as ns_error:
                    logger.debug(f"Failed to search namespace {namespace}: {ns_error}")
                    continue
            
            # Group chunks by document ID and keep the best scoring chunk for each document
            document_groups = {}
            for result in all_results:
                chunk_id = result.get("id", "")
                score = result.get("score", 0)
                
                # Extract base document ID (remove chunk suffix)
                if "_chunk_" in chunk_id:
                    base_doc_id = chunk_id.rsplit("_chunk_", 1)[0]
                else:
                    base_doc_id = chunk_id
                
                # Keep the highest scoring chunk for each document
                if base_doc_id not in document_groups or score > document_groups[base_doc_id].get("score", 0):
                    # Update the result to use base document ID
                    result_copy = result.copy()
                    result_copy["id"] = base_doc_id
                    document_groups[base_doc_id] = result_copy
            
            # Sort by score and take top results
            sorted_results = sorted(document_groups.values(), key=lambda x: x.get("score", 0), reverse=True)[:request.limit]
            
            # Convert to expected format
            formatted_results = []
            
            for result in sorted_results:
                content = result.get("content", "")
                title = result.get("title", "")
                sneak_peek = _create_sneak_peek(content)
                
                formatted_results.append({
                    "id": result.get("id"),
                    "title": title,  # Use title as-is
                    "content": content,  # Full content for detailed view
                    "sneak_peek": sneak_peek,  # Brief preview for search results
                    "source_type": result.get("source_type", "integration"),
                    "source_url": result.get("url", ""),
                    "last_modified": result.get("created_at", ""),
                    "document_type": result.get("metadata", {}).get("document_type", "document"),  # Simple fallback
                    "tags": result.get("tags", []),
                    "metadata": {
                        "source": result.get("source", ""),
                        "score": result.get("score", 0.0)
                    }
                })
            
            return {"results": formatted_results, "total": len(formatted_results)}
            
        except Exception as pinecone_error:
            error_msg = f"Pinecone search failed: {pinecone_error}"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@router.get("/integrations/{integration_name}/spaces")
async def list_integration_spaces(integration_name: str):
    """List spaces/workspaces for an integration"""
    integration = await integrations_manager.get_integration(integration_name)
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    
    try:
        spaces = await integration.list_spaces()
        return {"spaces": spaces}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list spaces: {str(e)}")

async def _get_full_document_content(vector_service, base_doc_id: str, namespace: str) -> dict:
    """Get the full document content by finding the first chunk of the document"""
    try:
        # Search for chunks of this document using a generic query
        results = await vector_service.search_similar(
            query="document",
            top_k=100,  # Get more results to find all chunks
            namespace=namespace
        )
        
        # Find all chunks of this document
        document_chunks = []
        for result in results:
            chunk_id = result.get("id", "")
            if chunk_id.startswith(base_doc_id + "_chunk_"):
                document_chunks.append(result)
        
        # Sort by chunk number to get the first chunk
        document_chunks.sort(key=lambda x: int(x.get("id", "").split("_chunk_")[-1]) if "_chunk_" in x.get("id", "") else 0)
        
        if document_chunks:
            return document_chunks[0]  # Return first chunk
                
    except Exception as e:
        logger.debug(f"Failed to get full document content for {base_doc_id}: {e}")
    
    return None

def _create_sneak_peek(content: str, max_length: int = 200) -> str:
    """Create a concise sneak peek of document content"""
    if not content:
        return "No content preview available"
    
    # Clean HTML if present
    clean_content = content
    if '<' in content and '>' in content:
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')
            clean_content = soup.get_text()
        except:
            pass  # Fall back to original content if parsing fails
    
    # Remove extra whitespace and newlines
    clean_content = ' '.join(clean_content.split())
    
    # If content is short enough, return it all
    if len(clean_content) <= max_length:
        return clean_content
    
    # Find a good breaking point
    truncated = clean_content[:max_length]
    
    # Try to break at sentence end
    for punct in ['. ', '! ', '? ']:
        last_punct = truncated.rfind(punct)
        if last_punct > max_length * 0.6:  # At least 60% of max length
            return truncated[:last_punct + 1] + "..."
    
    # Try to break at word boundary
    last_space = truncated.rfind(' ')
    if last_space > max_length * 0.8:  # At least 80% of max length
        return truncated[:last_space] + "..."
    
    # Just truncate and add ellipsis
    return truncated + "..."

@router.get("/engineering-documents")
async def search_engineering_documents(
    query: str = "",
    document_type: str = None,
    security_relevant_only: bool = False,
    limit: int = 50
):
    """Search for engineering documents using Pinecone vector database (required)"""
    try:
        # Pinecone vector service is required
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
        try:
            # Perform vector search across all relevant namespaces
            source_type_filter = None
            if security_relevant_only:
                # For security-relevant documents, we can use a specific source type or rely on metadata
                source_type_filter = "security_policy"  # Adjust based on your naming convention
            
            # Search across all namespaces that might contain documents
            namespaces = ["default", "confluence-main", "documents", "url-fetches"]
            all_results = []
            
            for namespace in namespaces:
                try:
                    namespace_results = await vector_service.search_similar(
                        query=query if query else "engineering", 
                        top_k=limit,
                        namespace=namespace,
                        source_type=source_type_filter
                    )
                    all_results.extend(namespace_results)
                except Exception as ns_error:
                    logger.debug(f"Failed to search namespace {namespace}: {ns_error}")
                    continue
            
            # Group chunks by document ID and get the first chunk content for each document
            document_groups = {}
            for result in all_results:
                chunk_id = result.get("id", "")
                score = result.get("score", 0)
                
                # Extract base document ID (remove chunk suffix)
                if "_chunk_" in chunk_id:
                    base_doc_id = chunk_id.rsplit("_chunk_", 1)[0]
                    # Extract namespace from chunk_id or use the current namespace
                    if "confluence" in chunk_id:
                        chunk_namespace = "confluence-main"
                    elif "document" in chunk_id:
                        chunk_namespace = "documents"
                    elif "url" in chunk_id:
                        chunk_namespace = "url-fetches"
                    else:
                        chunk_namespace = "default"
                else:
                    base_doc_id = chunk_id
                    chunk_namespace = "default"
                
                # Keep the highest scoring chunk for scoring purposes
                if base_doc_id not in document_groups or score > document_groups[base_doc_id].get("score", 0):
                    # Store the best scoring chunk but we'll get first chunk content later
                    result_copy = result.copy()
                    result_copy["id"] = base_doc_id
                    result_copy["_namespace"] = chunk_namespace
                    document_groups[base_doc_id] = result_copy
            
            # Get first chunk content for each document
            for base_doc_id, doc_result in document_groups.items():
                namespace = doc_result.get("_namespace", "default")
                first_chunk = await _get_full_document_content(vector_service, base_doc_id, namespace)
                
                if first_chunk:
                    # Use first chunk content but keep the best score
                    doc_result["content"] = first_chunk.get("content", doc_result.get("content", ""))
                    
                    # Better title selection - avoid chunk titles
                    chunk_title = first_chunk.get("title", "")
                    current_title = doc_result.get("title", "")
                    
                    if chunk_title and not chunk_title.startswith("chunk_") and not chunk_title.startswith("main_chunk"):
                        # Use chunk title if it's not a chunk title
                        doc_result["title"] = chunk_title
                    elif current_title and (current_title.startswith("chunk_") or current_title.startswith("main_chunk")):
                        # If current title is a chunk title, try to find a better one
                        doc_result["title"] = chunk_title or "Document"
                    else:
                        # Keep current title
                        doc_result["title"] = current_title or chunk_title or "Document"
                    
                    doc_result["url"] = first_chunk.get("url", doc_result.get("url", ""))
                
                # Remove temporary namespace field
                doc_result.pop("_namespace", None)
            
            # Sort by score and take top results
            results = sorted(document_groups.values(), key=lambda x: x.get("score", 0), reverse=True)[:limit]
            
            # Filter by document type if specified
            if document_type:
                from app.services.document_classifier import DocumentType
                try:
                    target_type = DocumentType(document_type)
                    results = [doc for doc in results if doc.get("metadata", {}).get("document_type") == target_type.value]
                except ValueError:
                    pass  # Invalid document type, return all
            
            # Format results with enhanced metadata
            formatted_results = []
            
            for doc in results:
                content = doc.get("content", "")
                title = doc.get("title", "")
                sneak_peek = _create_sneak_peek(content)
                
                result = {
                    "id": doc.get("id"),
                    "title": title,  # Use title as-is
                    "content": content,  # Full content for detailed view
                    "sneak_peek": sneak_peek,  # Brief preview for search results
                    "source_type": doc.get("source_type", "integration"),
                    "source_url": doc.get("url", ""),
                    "last_modified": doc.get("created_at", ""),
                    "document_type": doc.get("metadata", {}).get("document_type", "document"),  # Simple fallback
                    "security_relevance": doc.get("metadata", {}).get("security_relevant", False),
                    "tags": doc.get("tags", []),
                    "metadata": {
                        **doc.get("metadata", {}),
                        "score": doc.get("score", 0.0),
                        "source": doc.get("source", "")
                    }
                }
                
                # Add document metadata if available
                doc_metadata = doc.get("metadata", {})
                if doc_metadata:
                    result["components"] = doc_metadata.get("components", [])
                    result["technologies"] = doc_metadata.get("technologies", [])
                    result["security_controls"] = doc_metadata.get("security_controls", [])
                    result["stakeholders"] = doc_metadata.get("stakeholders", [])
                    result["version"] = doc_metadata.get("version", "")
                    result["author"] = doc_metadata.get("author", "")
                    result["compliance_standards"] = doc_metadata.get("compliance_standards", [])
                
                formatted_results.append(result)
            
            return {"results": formatted_results, "total": len(formatted_results)}
            
        except Exception as pinecone_error:
            error_msg = f"Pinecone search failed: {pinecone_error}"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@router.post("/search-and-analyze")
async def search_and_analyze_document(
    query: str,
    document_type: str = None,
    security_relevant_only: bool = False,
    db=Depends(get_db)
):
    """
    Search for the best matching document and automatically start analysis
    """
    try:
        # Pinecone vector service is required
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)
        
        # Perform vector search for top result
        source_type_filter = None
        if security_relevant_only:
            source_type_filter = "security_policy"
        
        results = await vector_service.search_similar(
            query=query if query else "engineering", 
            top_k=1,  # Only get the best match
            namespace="default",
            source_type=source_type_filter
        )
        
        # Filter by document type if specified
        if document_type:
            from app.services.document_classifier import DocumentType
            try:
                target_type = DocumentType(document_type)
                results = [doc for doc in results if doc.get("metadata", {}).get("document_type") == target_type.value]
            except ValueError:
                pass  # Invalid document type, return all
        
        if not results:
            return {
                "success": False,
                "message": "No documents found matching the search criteria",
                "auto_analysis": {"started": False, "message": "No documents found"}
            }
        
        # Get the best matching document
        best_match = results[0]
        document_id = best_match.get("id")
        
        # Extract original document ID from chunk ID if needed
        if document_id and "_chunk_" in document_id:
            document_id = document_id.rsplit("_chunk_", 1)[0]
        
        if not document_id:
            return {
                "success": False,
                "message": "Found document but missing document ID",
                "auto_analysis": {"started": False, "message": "Invalid document ID"}
            }
        
        # Auto-start analysis for the found document
        try:
            auto_analysis = await AutoAnalysisService.start_auto_analysis(
                document_id=document_id,
                document_title=best_match.get("title", f"Document {document_id}"),
                db_session=db,
                analysis_type="security_review"
            )
            
            logger.info(f"Auto-analysis result for searched document {document_id}: {auto_analysis}")
            
        except Exception as analysis_error:
            logger.warning(f"Failed to auto-start analysis for searched document {document_id}: {analysis_error}")
            auto_analysis = {
                "started": False,
                "error": str(analysis_error),
                "message": "Document found but analysis failed to start"
            }
        
        return {
            "success": True,
            "document": best_match,
            "auto_analysis": auto_analysis,
            "search_query": query,
            "match_score": best_match.get("score", 0.0)
        }
        
    except Exception as e:
        logger.error(f"Search and analyze failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Search and analyze failed: {str(e)}")

@router.get("/document-types")
async def get_document_types():
    """Get available document types for filtering"""
    from app.services.document_classifier import DocumentType
    
    return {
        "document_types": [
            {
                "value": doc_type.value,
                "label": doc_type.value.replace("_", " ").title(),
                "description": {
                    DocumentType.PRD: "Product Requirements Documents",
                    DocumentType.DESIGN_DOC: "Technical Design Documents",
                    DocumentType.ARCHITECTURE_DIAGRAM: "Architecture Diagrams and Infrastructure Docs",
                    DocumentType.TECHNICAL_SPEC: "Technical Specifications",
                    DocumentType.API_DOC: "API Documentation",
                    DocumentType.SECURITY_POLICY: "Security Policies and Guidelines",
                    DocumentType.COMPLIANCE_DOC: "Compliance and Regulatory Documents",
                    DocumentType.UNKNOWN: "Unclassified Documents"
                }[doc_type]
            }
            for doc_type in DocumentType
        ]
    }

@router.post("/fetch-document-by-url")
async def fetch_document_by_url(request: FetchDocumentRequest):
    """Fetch a document from a URL and convert it for analysis"""
    try:
        # Get URL from request body
        url = request.url
        if not url:
            raise HTTPException(status_code=400, detail="URL is required")
        
        from datetime import datetime
        from urllib.parse import urlparse

        import aiohttp
        import html2text
        from bs4 import BeautifulSoup

        # Validate URL
        parsed_url = urlparse(url)
        if not parsed_url.scheme or not parsed_url.netloc:
            raise HTTPException(status_code=400, detail="Invalid URL format")
        
        # Special handling for Confluence URLs
        headers = {}
        is_confluence_url = False
        
        # Check if this is a Confluence URL
        if ('confluence' in parsed_url.netloc.lower() or 
            'atlassian.net' in parsed_url.netloc.lower() or
            '/wiki/' in parsed_url.path or
            '/pages/' in parsed_url.path):
            is_confluence_url = True
            logger.info(f"Detected Confluence URL: {url}")
            
            # Try to get Confluence credentials from environment or stored integrations
            from app.credentials_service import IntegrationCredentialsService
            from app.database import get_db
            
            try:
                db = next(get_db())
                # Look for Confluence integrations (filter after getting all)
                all_integrations = IntegrationCredentialsService.list_active_integrations(db)
                confluence_integrations = [i for i in all_integrations if i.get('integration_type') == 'confluence']
                
                logger.info(f"Found {len(confluence_integrations)} Confluence integrations")
                
                if confluence_integrations:
                    # Use the first available Confluence integration
                    confluence_creds = IntegrationCredentialsService.get_credentials(
                        db, confluence_integrations[0]['integration_name']
                    )
                    logger.info(f"Retrieved credentials format: {list(confluence_creds.keys()) if confluence_creds else 'None'}")
                    
                    if confluence_creds and 'credentials' in confluence_creds:
                        # Add basic auth header for Confluence
                        auth_string = f"{confluence_creds['credentials']['username']}:{confluence_creds['credentials']['api_token']}"
                        headers['Authorization'] = f"Basic {base64.b64encode(auth_string.encode()).decode()}"
                        logger.info(f"Added authentication for Confluence integration: {confluence_integrations[0]['integration_name']}")
                    elif confluence_creds and 'username' in confluence_creds and 'api_token' in confluence_creds:
                        # Direct credentials format
                        auth_string = f"{confluence_creds['username']}:{confluence_creds['api_token']}"
                        headers['Authorization'] = f"Basic {base64.b64encode(auth_string.encode()).decode()}"
                        logger.info(f"Added authentication for Confluence integration: {confluence_integrations[0]['integration_name']} (direct format)")
                    else:
                        logger.warning(f"Confluence integration found but credentials format unexpected. Keys: {list(confluence_creds.keys()) if confluence_creds else 'None'}")
                else:
                    logger.warning("No Confluence integrations found, trying environment variables")
                    
                    # Fallback to environment variables
                    confluence_username = os.getenv('CONFLUENCE_USERNAME')
                    confluence_api_token = os.getenv('CONFLUENCE_API_TOKEN')
                    
                    if confluence_username and confluence_api_token:
                        auth_string = f"{confluence_username}:{confluence_api_token}"
                        headers['Authorization'] = f"Basic {base64.b64encode(auth_string.encode()).decode()}"
                        logger.info("Added authentication from environment variables")
                    else:
                        logger.warning("No Confluence credentials found in environment variables")
                        
                db.close()
            except Exception as e:
                logger.error(f"Could not get Confluence credentials: {e}")
                # Continue without authentication (might work for public pages)
        
        # Fetch the document
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=30), headers=headers) as response:
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status, 
                        detail=f"Failed to fetch URL: {response.status}"
                    )
                
                content_type = response.headers.get('content-type', '').lower()
                content = await response.text()
                
                # Process based on content type
                if 'html' in content_type:
                    # Parse HTML content
                    soup = BeautifulSoup(content, 'html.parser')
                    
                    # Remove script and style elements
                    for script in soup(["script", "style", "nav", "header", "footer"]):
                        script.decompose()
                    
                    # Extract title first - this is critical for proper document identification
                    title = None
                    
                    # Try multiple title extraction methods in order of preference
                    title_candidates = []
                    
                    # 1. For Confluence pages, try specific selectors first (more reliable)
                    if is_confluence_url:
                        confluence_title_selectors = [
                            '.page-title',
                            '.content-title',
                            '#title-text',
                            '.wiki-title',
                            'h1.page-title'
                        ]
                        for selector in confluence_title_selectors:
                            title_elem = soup.select_one(selector)
                            if title_elem:
                                title_text = title_elem.get_text().strip()
                                if title_text:
                                    title_candidates.append(title_text)
                    
                    # 2. Page title attribute or data-title (general case)
                    page_title = soup.find(attrs={'data-title': True}) or soup.find(class_='page-title')
                    if page_title:
                        title_text = page_title.get_text().strip()
                        if title_text:
                            title_candidates.append(title_text)
                    
                    # 3. h1 tags in main content (but not if they're too generic)
                    h1_tags = soup.find_all('h1')
                    for h1 in h1_tags:
                        h1_text = h1.get_text().strip()
                        if h1_text and len(h1_text) > 0:
                            # Skip very generic h1 tags for Confluence
                            if is_confluence_url and h1_text.lower() in ['confluence', 'home', 'dashboard']:
                                continue
                            title_candidates.append(h1_text)
                    
                    # 4. HTML title tag (least preferred for Confluence, but good for general HTML)
                    if soup.title:
                        title_text = soup.title.get_text().strip()
                        if title_text:
                            # For Confluence, prefer other candidates over generic HTML title
                            if is_confluence_url and any(word in title_text.lower() for word in ['confluence', 'atlassian', 'wiki']):
                                # Add HTML title as lower priority for Confluence
                                title_candidates.append(title_text)
                            else:
                                # For non-Confluence, HTML title is fine
                                title_candidates.insert(0, title_text)
                    
                    # Choose the best title (first non-empty candidate)
                    title = None
                    for candidate in title_candidates:
                        if candidate and len(candidate.strip()) > 0:
                            title = candidate.strip()
                            break
                    
                    # If still no title found, generate from URL
                    if not title:
                        path_parts = [p for p in parsed_url.path.split('/') if p and p != 'wiki' and p != 'pages' and p != 'confluence']
                        if path_parts:
                            title = path_parts[-1].replace('-', ' ').replace('_', ' ').title()
                        else:
                            title = f"Document from {parsed_url.netloc}"
                    
                    # Special handling for Confluence pages
                    if is_confluence_url:
                        # Configure html2text for better Confluence conversion
                        h = html2text.HTML2Text()
                        h.ignore_links = False
                        h.ignore_images = False
                        h.ignore_emphasis = False
                        h.body_width = 0  # Don't wrap lines
                        h.unicode_snob = True
                        h.mark_code = True
                        
                        # Store original HTML for image processing
                        original_html = content
                        
                        # Try to find the main content area in Confluence first
                        main_content_element = None
                        
                        # Look for common Confluence content selectors
                        content_selectors = [
                            '#main-content',
                            '.page-content',
                            '.wiki-content', 
                            '.content-body',
                            '.page-layout-body',
                            'main[role="main"]',
                            '.page-content-wrapper'
                        ]
                        
                        for selector in content_selectors:
                            content_elem = soup.select_one(selector)
                            if content_elem:
                                main_content_element = content_elem
                                break
                        
                        if main_content_element:
                            # Convert only the main content to markdown
                            main_content = h.handle(str(main_content_element))
                        else:
                            # Fallback: convert the entire body to markdown
                            # Remove unwanted elements first
                            for unwanted in soup(["script", "style", "nav", "header", "footer"]):
                                unwanted.decompose()
                            main_content = h.handle(str(soup.body))
                    else:
                        # Standard HTML processing - convert to markdown
                        h = html2text.HTML2Text()
                        h.ignore_links = False
                        h.ignore_images = False
                        h.ignore_emphasis = False
                        h.body_width = 0
                        h.unicode_snob = True
                        h.mark_code = True
                        
                        # Store original HTML for image processing
                        original_html = content
                        
                        # Remove unwanted elements
                        for unwanted in soup(["script", "style", "nav", "header", "footer"]):
                            unwanted.decompose()
                        
                        main_content = h.handle(str(soup.body))
                    
                elif 'markdown' in content_type or url.endswith('.md'):
                    # Process markdown
                    title = url.split('/')[-1].replace('.md', '').replace('-', ' ').title() or "Markdown Document"
                    main_content = content
                    original_html = None  # No original HTML for markdown files
                    
                else:
                    # Treat as plain text - try to extract title from first line or use URL-based title
                    lines = content.split('\n')
                    if lines and len(lines[0].strip()) > 0 and len(lines[0].strip()) < 100:
                        # First line might be a title if it's reasonably short
                        title = lines[0].strip()
                    else:
                        # Generate title from URL
                        path_parts = [p for p in parsed_url.path.split('/') if p and p != 'wiki' and p != 'pages' and p != 'confluence']
                        title = path_parts[-1].replace('-', ' ').replace('_', ' ').title() if path_parts else f"Document from {parsed_url.netloc}"
                    main_content = content
                    original_html = None  # No original HTML for plain text

                # IMPORTANT: Documents are stored ONLY in Pinecone vector database, NOT in SQL
                # DO NOT add SQL storage or any fallback mechanisms here
                # Pinecone is the single source of truth for all document storage
                document_id = f"url-{hash(url)}"
                logger.info(f"URL document will be indexed in Pinecone only: {document_id}")

                # Create document object
                document = {
                    "id": document_id,
                    "title": title,
                    "content": main_content[:2000] + "..." if len(main_content) > 2000 else main_content,
                    "source_type": "url",
                    "source_url": url,
                    "last_modified": response.headers.get('last-modified', datetime.utcnow().isoformat()),
                    "document_type": "external_url",
                    "security_relevance": False,  # Will be determined during analysis
                    "tags": ["external", "url"],
                    "metadata": {
                        "content_type": content_type,
                        "url_domain": parsed_url.netloc,
                        "fetched_at": datetime.utcnow().isoformat(),
                        "original_html": original_html[:5000] + "..." if original_html and len(original_html) > 5000 else original_html
                    }
                }
                
                # Index document in Pinecone vector database and auto-start analysis
                try:
                    from app.database import get_db
                    from app.services.vector_service import VectorService
                    
                    db = next(get_db())
                    
                    # Ensure database session is properly managed
                    try:
                        # Initialize vector service for Pinecone indexing
                        vector_service = VectorService()
                        
                        # Index the document in 'documents' namespace so it can be found by analysis endpoint
                        # Note: Using 'documents' namespace instead of 'url-fetches' for compatibility with analysis flow
                        vector_doc = {
                            'id': document['id'],
                            'content': document.get('content', ''),
                            'source': 'url-fetch',
                            'source_type': 'external_url',
                            'document_type': 'external_url',
                            'title': document.get('title', ''),
                            'url': document.get('source_url', ''),
                            'created_at': document.get('last_modified', ''),
                            'metadata': document.get('metadata', {})
                        }
                        try:
                            result = await vector_service.upsert_documents([vector_doc], namespace="documents", verify=True)
                            logger.info(f"Automatically indexed fetched document in Pinecone (documents namespace): {document['id']}")
                            document["indexed"] = True
                            document["indexing_stats"] = {
                                "indexed": 1 if result else 0,
                                "new": 1 if result else 0,
                                "updated": 0,
                                "storage_type": "pinecone"
                            }
                        except Exception as index_error:
                            logger.warning(f"Failed to index document {document['id']} in Pinecone: {index_error}")
                            document["indexed"] = False
                            document["indexing_error"] = str(index_error)
                            document["indexing_stats"] = {
                                "indexed": 0,
                                "new": 0,
                                "updated": 0,
                                "storage_type": "pinecone",
                                "error": str(index_error)
                            }
                        
                        # Auto-start analysis after successful indexing
                        if document.get("indexed", False):
                            try:
                                # Extract original document ID from chunk ID if needed
                                doc_id_for_analysis = document["id"]
                                if doc_id_for_analysis and "_chunk_" in doc_id_for_analysis:
                                    doc_id_for_analysis = doc_id_for_analysis.rsplit("_chunk_", 1)[0]
                                
                                auto_analysis = await AutoAnalysisService.start_auto_analysis(
                                    document_id=doc_id_for_analysis,
                                    document_title=document.get("title", f"Document {doc_id_for_analysis}"),
                                    db_session=db,
                                    analysis_type="security_review"
                                )
                                
                                document["auto_analysis"] = auto_analysis
                                logger.info(f"Auto-analysis result for {document['id']}: {auto_analysis}")
                                
                            except Exception as analysis_error:
                                logger.warning(f"Failed to auto-start analysis for document {document['id']}: {analysis_error}")
                                document["auto_analysis"] = {
                                    "started": False,
                                    "error": str(analysis_error),
                                    "message": "Document fetched but analysis failed to start"
                                }
                    
                    except Exception as indexing_error:
                        logger.warning(f"Failed to auto-index fetched document {document['id']}: {indexing_error}")
                        document["indexed"] = False
                        document["indexing_error"] = str(indexing_error)
                        document["auto_analysis"] = {
                            "started": False,
                            "error": str(indexing_error),
                            "message": "Document indexing failed"
                        }
                    except Exception as indexer_setup_error:
                        logger.warning(f"Could not setup indexer for auto-indexing: {indexer_setup_error}")
                        document["indexed"] = False
                        document["auto_analysis"] = {
                            "started": False,
                            "error": str(indexer_setup_error),
                            "message": "Indexer setup failed"
                        }
                    finally:
                        if db:
                            db.close()
                
                except Exception as outer_error:
                    logger.error(f"Unexpected error in document processing: {outer_error}")
                    document["indexed"] = False
                    document["auto_analysis"] = {
                        "started": False,
                        "error": str(outer_error),
                        "message": "Unexpected error occurred"
                    }
                
                return {
                    "success": True,
                    "document": document,
                    "auto_analysis": document.get("auto_analysis", {"started": False})
                }
                
    except aiohttp.ClientError as e:
        raise HTTPException(status_code=400, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching document: {str(e)}")

@router.get("/document-suggestions")
async def get_document_suggestions(query: str = "", limit: int = 10):
    """Get autocomplete suggestions for document search"""
    try:
        if not query or len(query) < 2:
            return {"suggestions": []}

        # Primary: suggestions from indexed docs
        indexed = _query_indexed_documents(query=query, limit=limit)
        if indexed:
            suggestions = []
            for doc in indexed[:limit]:
                preview = doc.get('content', '')
                suggestions.append({
                    "id": doc.get("id", ""),
                    "title": doc.get("title", ""),
                    "source_type": doc.get("source_type", "unknown"),
                    "source_url": doc.get("source_url", ""),
                    "tags": doc.get("tags", []),
                    "preview": preview[:100] + "..." if len(preview) > 100 else preview,
                })
            return {"suggestions": suggestions}
        
        # Debug: Check what integrations are available
        available_integrations = list(integrations_manager.integrations.keys())
        logger.info(f"Searching for suggestions with query: '{query}'")
        logger.info(f"Available integrations: {available_integrations}")
        
        # Search for documents matching the query
        documents = await integrations_manager.search_all(query, limit)
        logger.info(f"Found {len(documents)} documents from search")
        
        # If no integrations or no results, try fallback to indexed documents
        if not documents and len(available_integrations) == 0:
            logger.info("No integrations available, trying fallback search")
            try:
                # Try to search from the main engineering documents endpoint as fallback
                import aiohttp
                api_url = os.getenv('API_URL', 'http://localhost:8000')
                fallback_url = f"{api_url}/api/engineering-documents?query={query}&limit={limit}"
                
                async with aiohttp.ClientSession() as session:
                    async with session.get(fallback_url) as response:
                        if response.ok:
                            fallback_data = await response.json()
                            documents = fallback_data.get('results', [])
                            logger.info(f"Fallback search found {len(documents)} documents")
            except Exception as fallback_error:
                logger.warning(f"Fallback search failed: {fallback_error}")
        
        # Format suggestions
        suggestions = []
        for doc in documents[:limit]:
            suggestion = {
                "id": doc.get('id', ''),
                "title": doc.get('title', ''),
                "source_type": doc.get('source_type', 'unknown'),
                "source_url": doc.get('source_url', ''),
                "tags": doc.get('tags', []),
                "preview": doc.get('content', '')[:100] + "..." if len(doc.get('content', '')) > 100 else doc.get('content', '')
            }
            suggestions.append(suggestion)
        
        logger.info(f"Returning {len(suggestions)} suggestions")
        return {"suggestions": suggestions}
        
    except Exception as e:
        logger.error(f"Error getting document suggestions: {e}")
        return {"suggestions": []}

@router.post("/openai-key")
async def store_openai_key(request: dict):
    """Store OpenAI API key in database"""
    try:
        api_key = request.get('api_key')
        if not api_key:
            raise HTTPException(status_code=400, detail="API key is required")
        
        # Validate API key format (starts with 'sk-')
        if not api_key.startswith('sk-'):
            raise HTTPException(status_code=400, detail="Invalid OpenAI API key format")
        
        from app.credentials_service import IntegrationCredentialsService
        from app.database import get_db
        
        db = next(get_db())
        try:
            success = IntegrationCredentialsService.store_openai_key(db, api_key)
            if success:
                logger.info("OpenAI API key stored successfully")
                return {"success": True, "message": "OpenAI API key stored successfully"}
            else:
                raise HTTPException(status_code=500, detail="Failed to store OpenAI API key")
        finally:
            db.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error storing OpenAI API key: {e}")
        raise HTTPException(status_code=500, detail=f"Error storing OpenAI API key: {str(e)}")

@router.get("/openai-key")
async def get_openai_key():
    """Check if OpenAI API key exists and return masked version"""
    try:
        from app.credentials_service import IntegrationCredentialsService
        from app.database import get_db
        
        db = next(get_db())
        try:
            has_key = IntegrationCredentialsService.has_openai_key(db)
            if not has_key:
                return {"has_key": False, "message": "No OpenAI API key found"}
            
            # Get the key and mask it for security
            api_key = IntegrationCredentialsService.get_openai_key(db)
            if api_key:
                masked_key = api_key[:7] + "*" * (len(api_key) - 7)
                return {
                    "has_key": True, 
                    "masked_key": masked_key,
                    "message": "OpenAI API key is configured"
                }
            else:
                return {"has_key": False, "message": "No OpenAI API key found"}
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Error checking OpenAI API key: {e}")
        raise HTTPException(status_code=500, detail=f"Error checking OpenAI API key: {str(e)}")

@router.delete("/openai-key")
async def delete_openai_key():
    """Delete OpenAI API key from database"""
    try:
        from app.database import IntegrationCredentialsTable, get_db
        
        db = next(get_db())
        try:
            # Find and delete the OpenAI credentials
            creds_record = db.query(IntegrationCredentialsTable).filter(
                IntegrationCredentialsTable.integration_name == 'openai'
            ).first()
            
            if creds_record:
                db.delete(creds_record)
                db.commit()
                logger.info("OpenAI API key deleted successfully")
                return {"success": True, "message": "OpenAI API key deleted successfully"}
            else:
                return {"success": True, "message": "No OpenAI API key found to delete"}
        finally:
            db.close()
            
    except Exception as e:
        logger.error(f"Error deleting OpenAI API key: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting OpenAI API key: {str(e)}")
