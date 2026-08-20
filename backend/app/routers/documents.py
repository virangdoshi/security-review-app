import os
import uuid
from datetime import datetime
from typing import List, Optional

from app.database import get_db
from app.logging_config import get_logger
from app.models import Document, DocumentType, DocumentResponse, IndexedDocumentsListResponse, User
from app.rate_limit import limiter
from app.routers.auth import get_current_user
from app.services.auto_analysis_service import AutoAnalysisService
from app.services.document_service import DocumentService
from app.services.llm_service import LLMService
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile

logger = get_logger(__name__)

router = APIRouter()

@router.post("/upload")
@limiter.limit("30/minute")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    document_type: Optional[str] = Form(None),
    source_url: Optional[str] = Form(None),
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Upload documents for AI-powered analysis and threat assessment
    """
    try:
        # Validate file type
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        
        # Determine document type if not provided
        if not document_type:
            if file.filename.lower().endswith('.pdf'):
                document_type = DocumentType.PDF
            elif file.filename.lower().endswith(('.md', '.markdown')):
                document_type = DocumentType.MARKDOWN
            elif file.filename.lower().endswith(('.txt', '.text')):
                document_type = DocumentType.TEXT
            else:
                raise HTTPException(status_code=400, detail="Unsupported file type")
        
        from app.config import get_settings
        from app.upload_validation import read_upload_bounded

        upload_dir = get_settings().upload_dir
        os.makedirs(upload_dir, exist_ok=True)
        
        content = await read_upload_bounded(file)

        # Save file
        file_id = str(uuid.uuid4())
        file_extension = os.path.splitext(file.filename)[1]
        file_path = os.path.join(upload_dir, f"{file_id}{file_extension}")
        
        with open(file_path, "wb") as buffer:
            buffer.write(content)

        # Text-like uploads: pass decoded text. PDF/binary: omit content so DocumentService extracts from file_path.
        text_content = None
        if str(document_type).lower() in ("markdown", "md", "text", "txt"):
            try:
                text_content = content.decode("utf-8")
            except UnicodeDecodeError:
                text_content = content.decode("utf-8", errors="replace")

        doc_service = DocumentService(db)
        document = await doc_service.create_document(
            id=file_id,
            filename=file.filename,
            document_type=document_type,
            file_size_bytes=len(content),
            content=text_content,
            file_path=file_path,
            source_url=source_url
        )
        
        # Automatically index the uploaded document with vectorization
        try:
            # The document is already vectorized during creation in DocumentService
            # No additional indexing needed - it's handled in create_document()
            logger.info(f"Document {file_id} automatically vectorized during upload")
                
        except Exception as indexing_error:
            logger.warning(f"Failed to auto-index uploaded document {file_id}: {indexing_error}")
        
        # Auto-start analysis after successful upload and indexing
        try:
            auto_analysis = await AutoAnalysisService.start_auto_analysis(
                document_id=document.id,
                document_title=document.filename,
                db_session=db,
                analysis_type="security_review",
                user_id=str(current_user.id),
            )
            
            logger.info(f"Auto-analysis result for uploaded document {document.id}: {auto_analysis}")
            
        except Exception as analysis_error:
            logger.warning(f"Failed to auto-start analysis for uploaded document {document.id}: {analysis_error}")
            auto_analysis = {
                "started": False,
                "error": str(analysis_error),
                "message": "Document uploaded but analysis failed to start"
            }
        
        # Add auto_analysis info to response
        document_dict = document.dict()
        document_dict["auto_analysis"] = auto_analysis
        
        return document_dict
        
    except Exception as e:
        logger.error(f"Upload failed with error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@router.get("/documents", response_model=List[DocumentResponse])
async def list_documents_api(
    skip: int = 0,
    limit: int = 50,
    document_type: Optional[str] = None,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """List all documents from Pinecone (no SQL)."""
    try:
        doc_service = DocumentService(db)
        documents = await doc_service.list_documents(skip=skip, limit=limit, document_type=document_type)
        return [
            DocumentResponse(
                id=doc.id,
                filename=doc.filename,
                document_type=doc.document_type,
                uploaded_at=doc.uploaded_at,
                size_bytes=doc.size_bytes or 0,
                status=doc.status,
                source_url=doc.source_url or ''
            )
            for doc in documents
        ]
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list documents: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list documents: {str(e)}")


@router.get("/indexed", response_model=IndexedDocumentsListResponse)
async def list_all_indexed_documents(
    skip: int = 0,
    limit: int = 100,
    document_type: Optional[str] = None,
    q: Optional[str] = Query(None, description="Filter by substring: title, id, URL, or uploaded filename"),
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """List unique documents from the documents table (excludes analysis/review rows)."""
    try:
        limit = min(max(limit, 1), 500)
        skip = max(skip, 0)
        doc_service = DocumentService(db)
        documents, total = await doc_service.list_all_indexed_documents(
            skip=skip, limit=limit, document_type=document_type, q=q
        )
        return IndexedDocumentsListResponse(
            total=total,
            skip=skip,
            limit=limit,
            documents=[
                DocumentResponse(
                    id=doc.id,
                    filename=doc.filename,
                    document_type=str(doc.document_type.value if hasattr(doc.document_type, "value") else doc.document_type),
                    uploaded_at=doc.uploaded_at,
                    size_bytes=doc.size_bytes or 0,
                    status=doc.status or "indexed",
                    source_url=doc.source_url or "",
                    pinecone_namespace=(doc.metadata or {}).get("pinecone_namespace"),
                )
                for doc in documents
            ],
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list indexed documents: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to list indexed documents: {str(e)}")


@router.get("/search")
async def search_documents(
    q: str,
    limit: int = 50,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Search documents using vector similarity
    """
    try:
        from app.services.vector_service import VectorService
        
        vector_service = VectorService()
        if not vector_service.enabled:
            raise HTTPException(status_code=503, detail="Search service not available")
        
        # Search across document namespaces
        namespaces = ["documents", "confluence-main", "url-fetches", "default"]
        all_results = []
        
        for namespace in namespaces:
            try:
                results = await vector_service.search_similar(
                    query=q,
                    top_k=limit,
                    namespace=namespace
                )
                all_results.extend(results)
            except Exception as ns_error:
                logger.debug(f"Failed to search namespace {namespace}: {ns_error}")
                continue
        
        # Deduplicate by document ID
        seen_ids = set()
        unique_documents = []
        
        for result in all_results:
            doc_id = result.get("id", "")
            if "_chunk_" in doc_id:
                doc_id = doc_id.rsplit("_chunk_", 1)[0]
            
            if doc_id not in seen_ids:
                seen_ids.add(doc_id)
                unique_documents.append({
                    "id": doc_id,
                    "filename": result.get("title", ""),
                    "content": result.get("content", ""),
                    "document_type": result.get("metadata", {}).get("document_type", "unknown"),
                    "source_url": result.get("url", ""),
                    "metadata": {
                        "title": result.get("title", ""),
                        "score": result.get("score", 0.0)
                    }
                })
        
        # Sort by score and limit
        unique_documents.sort(key=lambda x: x.get("metadata", {}).get("score", 0), reverse=True)
        unique_documents = unique_documents[:limit]
        
        return {"documents": unique_documents, "total": len(unique_documents)}
        
    except Exception as e:
        logger.error(f"Search failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@router.get("/", response_model=List[Document])
async def list_documents_root(
    skip: int = 0,
    limit: int = 50,
    document_type: Optional[str] = None,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """List uploaded documents (Pinecone-backed; same source as GET /documents)."""
    try:
        doc_service = DocumentService(db)
        return await doc_service.list_documents(skip=skip, limit=limit, document_type=document_type)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list documents: {str(e)}")

@router.get("/{document_id}", response_model=Document)
async def get_document(
    document_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Get document details
    """
    try:
        doc_service = DocumentService(db)
        document = await doc_service.get_document(document_id)
        
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
            
        return document
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get document: {str(e)}")

@router.get("/{document_id}/content")
async def get_document_content(
    document_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Get document content
    """
    try:
        doc_service = DocumentService(db)
        content = await doc_service.get_document_content(document_id)
        
        if not content:
            raise HTTPException(status_code=404, detail="Document not found")
            
        return {"content": content}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get document content: {str(e)}")

@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Delete a document
    """
    try:
        doc_service = DocumentService(db)
        success = await doc_service.delete_document(document_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Document not found")
            
        return {"message": "Document deleted successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete document: {str(e)}")

@router.post("/{document_id}/process")
async def process_document(
    document_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Process document content (extract text, etc.)
    """
    try:
        doc_service = DocumentService(db)
        success = await doc_service.process_document(document_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Document not found")
            
        return {"message": "Document processed successfully"}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")

@router.post("/{document_id}/summary")
async def generate_document_summary(
    document_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Generate a comprehensive summary of document content using LLM
    """
    try:
        # Get document content
        doc_service = DocumentService(db)
        content = await doc_service.get_document_content(document_id)
        
        if not content:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Get document metadata
        document = await doc_service.get_document(document_id)
        document_title = document.filename if document else "Document"
        
        # Generate summary using LLM
        llm_service = LLMService()
        # Apply user's saved LLM provider from settings (parity with analysis)
        try:
            from app.database import UserSettingsTable
            setting = db.query(UserSettingsTable).filter(
                UserSettingsTable.user_id == "default",
                UserSettingsTable.setting_key == "llm_provider"
            ).first()
            if setting and setting.setting_value:
                chosen = setting.setting_value.strip().lower()
                if chosen in ("openai", "anthropic", "gemini"):
                    has_client = (
                        (chosen == "openai" and llm_service.openai_client) or
                        (chosen == "anthropic" and llm_service.anthropic_client) or
                        (chosen == "gemini" and llm_service.gemini_client)
                    )
                    if has_client:
                        llm_service.default_provider = chosen
        except Exception:
            pass
        summary = await llm_service.generate_document_summary(content, document_title)
        
        if not summary:
            raise HTTPException(status_code=500, detail="Failed to generate document summary")
            
        return {"summary": summary}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate document summary: {str(e)}")

@router.put("/{document_id}/source-url")
async def update_document_source_url(
    document_id: str,
    source_url: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),

):
    """
    Update the source URL (KB link) for a document
    """
    try:
        doc_service = DocumentService(db)
        
        # Check if document exists
        document = await doc_service.get_document(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        
        # Update the source URL in Pinecone
        try:
            # Get current document from Pinecone
            current_doc = await doc_service.vector_service.get_document_by_id(document_id, namespace="documents")
            
            if current_doc:
                # Update document with new source URL
                updated_data = {
                    'id': document_id,
                    'content': current_doc.get('content', ''),
                    'source': current_doc.get('source', 'document_upload'),
                    'source_type': current_doc.get('source_type', 'document'),
                    'title': current_doc.get('title', ''),
                    'url': source_url,  # Updated URL
                    'created_at': current_doc.get('created_at', datetime.utcnow().isoformat()),
                    'tags': current_doc.get('tags', []),
                    'document_type': current_doc.get('metadata', {}).get('document_type', 'unknown'),
                    'security_relevant': current_doc.get('metadata', {}).get('security_relevant', False)
                }
                
                # Delete old document and ingest updated one
                await doc_service.vector_service.delete_documents([document_id], namespace="documents")
                await doc_service.vector_service.process_and_ingest_document(updated_data, namespace="documents")

                # Get updated document (Pinecone only; no SQL sync)
                updated_document = await doc_service.get_document(document_id)
                return {"message": "Source URL updated successfully", "document": updated_document}
            else:
                raise HTTPException(status_code=404, detail="Document not found")
                
        except Exception as update_error:
            logger.error(f"Failed to update document in Pinecone: {update_error}")
            raise HTTPException(status_code=500, detail=f"Failed to update source URL: {str(update_error)}")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update source URL: {str(e)}")
