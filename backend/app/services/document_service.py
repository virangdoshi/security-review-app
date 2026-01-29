import os
import weakref
from datetime import datetime
from typing import List, Optional

import PyPDF2
from app.logging_config import get_request_aware_logger, log_performance
from app.models import Document
from app.services.vector_service import VectorService
from sqlalchemy.orm import Session

logger = get_request_aware_logger(__name__)

# Track DocumentService instances for debugging
_active_services = weakref.WeakSet()

def get_active_document_services_count():
    """Get count of active DocumentService instances (for debugging)"""
    return len(_active_services)

class DocumentService:
    """Document service with Pinecone vector database as primary storage"""
    
    def __init__(self, db: Session):
        self.db = db
        self._created_at = datetime.utcnow()
        self._instance_id = id(self)
        
        # Initialize vector service
        self.vector_service = VectorService()
        if not self.vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        
        # Track this instance
        _active_services.add(self)
        
        logger.info("DocumentService initialized", {
            'instance_id': self._instance_id,
            'vector_service_enabled': self.vector_service.enabled,
            'active_services_count': len(_active_services),
            'db_session_id': id(db) if db else None
        })

    def __del__(self):
        """Destructor for cleanup logging"""
        try:
            logger.debug("DocumentService being destroyed", {
                'instance_id': getattr(self, '_instance_id', 'unknown'),
                'age_seconds': (datetime.utcnow() - getattr(self, '_created_at', datetime.utcnow())).total_seconds(),
                'active_services_count': len(_active_services)
            })
        except:
            pass  # Ignore errors during cleanup

    @log_performance("create_document")
    async def create_document(
        self,
        id: str,
        filename: str,
        document_type: str,
        file_size_bytes: int,
        content: Optional[str] = None,
        file_path: Optional[str] = None,
        source_url: Optional[str] = None
    ) -> Document:
        """Create a new document record using Pinecone vector database"""
        logger.info("Creating document record", {
            'document_id': id,
            'filename': filename,
            'document_type': document_type,
            'file_size_bytes': file_size_bytes,
            'has_content': content is not None
        })
        
        try:
            # Extract content from file if not provided
            if not content and file_path:
                if document_type.lower() == 'pdf':
                    content = await self._extract_pdf_content(file_path)
                elif document_type.lower() in ['markdown', 'md']:
                    content = await self._extract_markdown_content(file_path)
                elif document_type.lower() in ['text', 'txt']:
                    content = await self._extract_markdown_content(file_path)
                else:
                    content = f"Unsupported document type: {document_type}"
            
            # Create document for Pinecone
            document_data = {
                'id': id,
                'content': content or '',
                'source': 'document_upload',
                'source_type': 'document',
                'title': filename,
                'url': source_url or '',
                'created_at': datetime.utcnow().isoformat(),
                'tags': ['document', document_type],
                'document_type': document_type,
                'security_relevant': False
            }
            
            # Ingest document into Pinecone with image processing
            result = await self.vector_service.process_and_ingest_document(
                document_data,
                namespace="documents",
                process_images=True,
                confluence_client=None,  # Will be set if available
                pinecone_index=self.vector_service.index
            )
            
            # CRITICAL: result is a dict with 'success' key, not a boolean
            if not result.get("success"):
                error_msg = f"Failed to ingest document {id} into Pinecone: {result.get('error', 'Unknown error')}"
                logger.error(error_msg, {
                    'document_id': id,
                    'result': result,
                    'chunks_processed': result.get('chunks_processed', 0)
                })
                raise RuntimeError(error_msg)
            
            logger.info(f"Document successfully indexed in Pinecone", {
                'document_id': id,
                'chunks_processed': result.get('chunks_processed', 0),
                'namespace': 'documents'
            })
            
            # Store document metadata and content in SQL for reference
            await self._store_document_metadata(id, filename, document_type, file_size_bytes, file_path, source_url, content)
            
            logger.info(f"Document created successfully", {
                'document_id': id,
                'filename': filename,
                'document_type': document_type,
                'file_size_bytes': file_size_bytes,
                'storage_type': 'pinecone'
            })
            
            return Document(
                id=id,
                filename=filename,
                document_type=document_type,
                uploaded_at=datetime.utcnow(),
                size_bytes=file_size_bytes,
                status="uploaded",
                source_url=source_url
            )
            
        except Exception as e:
            logger.error(f"Failed to create document", {
                'document_id': id,
                'error': str(e),
                'error_type': type(e).__name__
            })
            raise

    async def _store_document_metadata(self, id: str, filename: str, document_type: str, file_size_bytes: int, file_path: Optional[str], source_url: Optional[str], content: Optional[str] = None) -> None:
        """Store document metadata and content in SQL for reference"""
        try:
            from app.database import DocumentTable

            # Check if document already exists
            existing = self.db.query(DocumentTable).filter(DocumentTable.id == id).first()
            
            if existing:
                # Update existing document
                existing.filename = filename
                existing.document_type = document_type
                existing.size_bytes = file_size_bytes
                existing.file_path = file_path
                existing.source_url = source_url
                existing.content = content
                existing.uploaded_at = datetime.utcnow()
                existing.status = "uploaded"
            else:
                # Create new record with content
                db_document = DocumentTable(
                    id=id,
                    filename=filename,
                    document_type=document_type,
                    size_bytes=file_size_bytes,
                    uploaded_at=datetime.utcnow(),
                    status="uploaded",
                    file_path=file_path,
                    source_url=source_url,
                    content=content
                )
                self.db.add(db_document)
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Failed to store minimal metadata for document {id}: {e}")
            # Don't raise - this is non-critical

    async def get_document_metadata_sql(self, document_id: str) -> Optional[Document]:
        """Get document metadata from SQL database only (no Pinecone lookup)"""
        try:
            from app.database import DocumentTable
            
            db_document = self.db.query(DocumentTable).filter(DocumentTable.id == document_id).first()
            
            if db_document:
                return Document(
                    id=db_document.id,
                    filename=db_document.filename,
                    document_type=db_document.document_type,
                    uploaded_at=db_document.uploaded_at,
                    size_bytes=db_document.size_bytes or 0,
                    status=db_document.status,
                    source_url=db_document.source_url or ''
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get document metadata from SQL {document_id}: {e}", exc_info=True)
            return None

    async def get_document(self, document_id: str) -> Optional[Document]:
        """Get a document by ID - FAST SQL-first, then Pinecone with reduced retries"""
        try:
            # FAST PATH: Try SQL first (no network calls)
            from app.database import DocumentTable
            db_document = self.db.query(DocumentTable).filter(DocumentTable.id == document_id).first()
            if db_document:
                logger.debug(f"Document {document_id} found in SQL (fast path)")
                return Document(
                    id=db_document.id,
                    filename=db_document.filename,
                    document_type=db_document.document_type,
                    uploaded_at=db_document.uploaded_at,
                    size_bytes=db_document.size_bytes or 0,
                    status=db_document.status,
                    source_url=db_document.source_url or ''
                )
            
            # SLOW PATH: Try Pinecone with reduced retries
            namespaces_to_try = ["documents", "confluence-main", "url-fetches", "default"]
            document = None
            found_namespace = None
            
            for namespace in namespaces_to_try:
                # REDUCED RETRIES: Only 1 retry instead of 5 for faster response
                document = await self.vector_service.get_document_by_id(
                    document_id, namespace=namespace, max_retries=1, retry_delay=0.1
                )
                if document:
                    found_namespace = namespace
                    logger.debug(f"Document {document_id} retrieved from Pinecone namespace '{namespace}'")
                    break
            
            if document:
                # Handle both ISO format and RFC 2822 format dates
                created_at_str = document.get('created_at', datetime.utcnow().isoformat())
                try:
                    uploaded_at = datetime.fromisoformat(created_at_str)
                except ValueError:
                    # Try parsing RFC 2822 format (e.g., "Fri, 23 Jan 2026 20:54:05 GMT")
                    try:
                        from email.utils import parsedate_to_datetime
                        uploaded_at = parsedate_to_datetime(created_at_str)
                    except (ValueError, TypeError):
                        # Fallback to current time if both formats fail
                        uploaded_at = datetime.utcnow()
                
                return Document(
                    id=document.get('id'),
                    filename=document.get('title', ''),
                    document_type=document.get('metadata', {}).get('document_type', 'unknown'),
                    uploaded_at=uploaded_at,
                    size_bytes=0,  # Not stored in Pinecone
                    status="uploaded",
                    source_url=document.get('url', '')
                )
            
            # If not found by direct ID, try to find chunked documents by original_doc_id
            # This handles Confluence documents which are chunked and stored with different IDs
            for namespace in namespaces_to_try:
                chunks = await self.vector_service.get_document_chunks_by_original_id(document_id, namespace=namespace)
                if chunks:
                    logger.debug(f"Document {document_id} found as {len(chunks)} chunks in namespace '{namespace}'")
                    
                    # Combine all chunks into a single document
                    combined_content = ""
                    title = ""
                    url = ""
                    document_type = "external_url"
                    created_at = datetime.utcnow().isoformat()
                    
                    for chunk in chunks:
                        combined_content += chunk.get('content', '') + "\n"
                        
                        # Better title selection logic for chunked documents
                        chunk_title = chunk.get('title', '')
                        if not title:
                            title = chunk_title
                        elif chunk_title and not chunk_title.startswith('chunk_') and not chunk_title.startswith('main_chunk'):
                            # Prefer non-chunk titles (likely the real document title)
                            title = chunk_title
                        
                        if not url:
                            url = chunk.get('url', '')
                        if chunk.get('document_type'):
                            document_type = chunk.get('document_type')
                        if chunk.get('created_at'):
                            created_at = chunk.get('created_at')
                    
                    # Handle both ISO format and RFC 2822 format dates for chunked documents
                    try:
                        uploaded_at = datetime.fromisoformat(created_at)
                    except ValueError:
                        # Try parsing RFC 2822 format (e.g., "Fri, 23 Jan 2026 20:54:05 GMT")
                        try:
                            from email.utils import parsedate_to_datetime
                            uploaded_at = parsedate_to_datetime(created_at)
                        except (ValueError, TypeError):
                            # Fallback to current time if both formats fail
                            uploaded_at = datetime.utcnow()
                    
                    return Document(
                        id=document_id,
                        filename=title,
                        document_type=document_type,
                        uploaded_at=uploaded_at,
                        size_bytes=len(combined_content.encode('utf-8')),
                        status="uploaded",
                        source_url=url
                    )
            
            # For URL documents, check Pinecone url-fetches namespace specifically
            if document_id.startswith("url-"):
                logger.debug(f"URL document {document_id} not in SQL, checking Pinecone url-fetches namespace")
                url_chunks = await self.vector_service.get_document_chunks_by_original_id(document_id, namespace="url-fetches")
                if url_chunks:
                    # Combine URL chunks into document
                    combined_content = ""
                    title = "URL Document"
                    url = ""
                    created_at = datetime.utcnow().isoformat()
                    
                    for chunk in url_chunks:
                        combined_content += chunk.get('content', '') + "\n"
                        
                        # Better title selection logic for URL chunks
                        chunk_title = chunk.get('title', '')
                        if chunk_title and title == "URL Document":
                            title = chunk_title
                        elif chunk_title and not chunk_title.startswith('chunk_') and not chunk_title.startswith('main_chunk'):
                            # Prefer non-chunk titles (likely the real document title)
                            title = chunk_title
                        
                        if chunk.get('url'):
                            url = chunk.get('url')
                        if chunk.get('created_at'):
                            created_at = chunk.get('created_at')
                    
                    # Handle both ISO format and RFC 2822 format dates for URL documents
                    try:
                        uploaded_at = datetime.fromisoformat(created_at)
                    except ValueError:
                        # Try parsing RFC 2822 format (e.g., "Fri, 23 Jan 2026 20:54:05 GMT")
                        try:
                            from email.utils import parsedate_to_datetime
                            uploaded_at = parsedate_to_datetime(created_at)
                        except (ValueError, TypeError):
                            # Fallback to current time if both formats fail
                            uploaded_at = datetime.utcnow()
                    
                    logger.info(f"URL document {document_id} reconstructed from {len(url_chunks)} Pinecone chunks")
                    return Document(
                        id=document_id,
                        filename=title,
                        document_type="external_url",
                        uploaded_at=uploaded_at,
                        size_bytes=len(combined_content.encode('utf-8')),
                        status="uploaded",
                        source_url=url
                    )
            
            # Fallback to SQL database for non-URL documents
            logger.info(f"Document {document_id} not found in Pinecone namespaces {namespaces_to_try}, checking SQL database")
            from app.database import DocumentTable
            
            db_document = self.db.query(DocumentTable).filter(DocumentTable.id == document_id).first()
            
            if db_document:
                logger.info(f"Document {document_id} found in SQL database")
                return Document(
                    id=db_document.id,
                    filename=db_document.filename,
                    document_type=db_document.document_type,
                    uploaded_at=db_document.uploaded_at,
                    size_bytes=db_document.size_bytes or 0,
                    status=db_document.status,
                    source_url=db_document.source_url or ''
                )
            
            logger.warning(f"Document {document_id} not found in Pinecone (tried namespaces: {namespaces_to_try}) or SQL database")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get document {document_id}: {e}", exc_info=True)
            return None

    async def list_documents(
        self,
        skip: int = 0,
        limit: int = 50,
        document_type: Optional[str] = None
    ) -> List[Document]:
        """List documents from Pinecone vector database with optional filtering"""
        try:
            # Search for all documents in Pinecone
            results = await self.vector_service.search_similar(
                query="",  # Empty query to get all documents
                top_k=limit + skip,
                namespace="documents"
            )
            
            # Convert to Document objects
            documents = []
            for result in results[skip:skip + limit]:
                doc_type = result.get('metadata', {}).get('document_type', 'unknown')
                
                # Filter by document type if specified
                if document_type and doc_type != document_type:
                    continue
                
                documents.append(Document(
                    id=result.get('id'),
                    filename=result.get('title', ''),
                    document_type=doc_type,
                    uploaded_at=datetime.fromisoformat(result.get('created_at', datetime.utcnow().isoformat())),
                    size_bytes=0,  # Not stored in Pinecone
                    status="uploaded",
                    source_url=result.get('url', '')
                ))
            
            return documents
            
        except Exception as e:
            logger.error(f"Failed to list documents: {e}")
            return []

    async def get_document_content_sql(self, document_id: str) -> Optional[str]:
        """Get document content from SQL database only (no Pinecone lookup)"""
        try:
            from app.database import DocumentTable
            
            db_document = self.db.query(DocumentTable).filter(DocumentTable.id == document_id).first()
            
            if db_document and db_document.content:
                return db_document.content
            
            # If no content in SQL, try to fetch from original source for Confluence documents
            if db_document and db_document.source_url and 'atlassian.net' in db_document.source_url:
                logger.info(f"Content missing from SQL, attempting to fetch from Confluence for {document_id}")
                try:
                    # Try to fetch content from Confluence
                    from app.services.knowledge_integrations import ConfluenceIntegration
                    confluence = ConfluenceIntegration()
                    # Extract page ID from URL
                    import re
                    page_id_match = re.search(r'/pages/(\d+)', db_document.source_url)
                    if page_id_match:
                        page_id = page_id_match.group(1)
                        confluence_doc = await confluence.get_document(f"confluence-{page_id}")
                        if confluence_doc and confluence_doc.content:
                            logger.info(f"Successfully fetched content from Confluence for {document_id}")
                            return confluence_doc.content
                except Exception as e:
                    logger.warning(f"Failed to fetch content from Confluence for {document_id}: {e}")
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get document content from SQL {document_id}: {e}", exc_info=True)
            return None

    async def get_document_content(self, document_id: str) -> Optional[str]:
        """Extract and return document content (tries SQL first, then Pinecone)"""
        try:
            # First try SQL database (faster and more reliable)
            logger.debug(f"Trying to get document content from SQL for {document_id}")
            sql_content = await self.get_document_content_sql(document_id)
            if sql_content:
                logger.debug(f"Successfully retrieved content from SQL for {document_id}")
                return sql_content
            
            # If SQL fails, try Pinecone as fallback
            logger.debug(f"SQL content not found, trying Pinecone for {document_id}")
            if self.vector_service:
                document = await self.vector_service.get_document_by_id(document_id, namespace="documents")
                
                if document and document.get('content'):
                    logger.debug(f"Successfully retrieved content from Pinecone for {document_id}")
                    return document.get('content', '')
            
            logger.warning(f"Could not find document content in either SQL or Pinecone for {document_id}")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get document content {document_id}: {e}")
            return None

    async def get_document_original_html(self, document_id: str) -> Optional[str]:
        """Extract and return original HTML from document metadata for image processing"""
        try:
            # Get document from Pinecone
            document = await self.vector_service.get_document_by_id(document_id, namespace="documents")
            
            if not document:
                return None
            
            # Return original HTML from metadata if available
            metadata = document.get('metadata', {})
            return metadata.get('original_html')
            
        except Exception as e:
            logger.error(f"Failed to get document original HTML {document_id}: {e}")
            return None

    async def _extract_pdf_content(self, file_path: str) -> str:
        """Extract text content from PDF file"""
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text = ""
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    text += page.extract_text() + "\n"
                return text
        except Exception as e:
            return f"Error extracting PDF content: {str(e)}"

    async def _extract_markdown_content(self, file_path: str) -> str:
        """Extract content from Markdown file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                return file.read()
        except Exception as e:
            return f"Error extracting Markdown content: {str(e)}"

    async def process_document(self, document_id: str) -> bool:
        """Process document (extract content, etc.)"""
        try:
            content = await self.get_document_content(document_id)
            return content is not None
        except Exception:
            return False

    async def delete_document(self, document_id: str) -> bool:
        """Delete a document from Pinecone vector database"""
        try:
            # Delete from Pinecone
            success = await self.vector_service.delete_documents([document_id], namespace="documents")
            
            if not success:
                logger.error(f"Failed to delete document {document_id} from Pinecone")
                return False
            
            # Delete minimal metadata from SQL
            await self._delete_document_metadata(document_id)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete document {document_id}: {e}")
            return False
    
    async def _delete_document_metadata(self, document_id: str) -> None:
        """Delete minimal metadata from SQL"""
        try:
            from app.database import DocumentTable
            
            db_document = self.db.query(DocumentTable).filter(
                DocumentTable.id == document_id
            ).first()
            
            if db_document:
                # Delete file from filesystem if it exists
                if db_document.file_path and os.path.exists(db_document.file_path):
                    os.remove(db_document.file_path)
                
                # Delete from database
                self.db.delete(db_document)
                self.db.commit()
                
        except Exception as e:
            logger.error(f"Failed to delete metadata for document {document_id}: {e}")
            # Don't raise - this is non-critical
