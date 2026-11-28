import os
import weakref
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pypdf import PdfReader
from app.logging_config import get_request_aware_logger, log_performance
from app.models import Document, DocumentType
from app.services.vector_service import VectorService
from sqlalchemy.orm import Session

logger = get_request_aware_logger(__name__)

# Track DocumentService instances for debugging
_active_services = weakref.WeakSet()

def _coerce_document_type(value: Optional[str]) -> DocumentType:
    if not value:
        return DocumentType.DOCUMENT
    try:
        return DocumentType(str(value).lower())
    except ValueError:
        return DocumentType.DOCUMENT

def get_active_document_services_count():
    """Get count of active DocumentService instances (for debugging)"""
    return len(_active_services)

class DocumentService:
    """Document service with Pinecone vector database as primary storage"""
    
    def __init__(self, db: Session, user_id: str = ""):
        self.db = db
        self.user_id = (user_id or "").strip()
        self._created_at = datetime.utcnow()
        self._instance_id = id(self)
        
        # Initialize vector service (soft-degrade: SQL catalog ops still work)
        self.vector_service = VectorService()
        if not self.vector_service.enabled:
            logger.warning(
                "Pinecone vector service is not enabled; vector-backed document "
                "operations will fail until configured",
                {
                    "instance_id": self._instance_id,
                    "user_id": self.user_id or None,
                },
            )
        
        # Track this instance
        _active_services.add(self)
        
        logger.info("DocumentService initialized", {
            'instance_id': self._instance_id,
            'vector_service_enabled': self.vector_service.enabled,
            'active_services_count': len(_active_services),
            'db_session_id': id(db) if db else None,
            'user_id': self.user_id or None,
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

    def _local_fallback_enabled(self) -> bool:
        """Whether this explicitly opted-in development fallback may be used."""
        from app.config import get_settings

        settings = get_settings()
        return bool(
            settings.enable_local_document_fallback
            and not settings.is_production_like
        )

    def _is_placeholder_title(self, title: str) -> bool:
        normalized = " ".join((title or "").strip().lower().split())
        if not normalized:
            return True
        poor_patterns = (
            "log in with atlassian account",
            "login with atlassian account",
            "login in with atlassian account",
            "javascript is disabled",
            "atlassian javascript load error",
            "viewpage.action",
            "viewpage",
            "untitled",
            "unknown",
        )
        if normalized in {"confluence", "atlassian", "url document"}:
            return True
        return any(p in normalized for p in poor_patterns)

    def _resolve_display_title(
        self,
        candidates: List[str],
        content: str = "",
        url: str = "",
    ) -> str:
        # First prefer explicit non-placeholder source titles from metadata.
        for candidate in candidates:
            cleaned = (candidate or "").strip()
            if cleaned and not self._is_placeholder_title(cleaned):
                return cleaned

        # If we only have placeholders, defer to vector service title extraction.
        fallback_seed = next((c for c in candidates if (c or "").strip()), "")
        try:
            generated = self.vector_service._generate_better_title(fallback_seed, content or "", url or "")
            if generated and not self._is_placeholder_title(generated):
                return generated
            if generated:
                return generated
        except Exception:
            pass
        return fallback_seed or "Untitled Document"

    @log_performance("create_document")
    async def create_document(
        self,
        id: str,
        filename: str,
        document_type: str,
        file_size_bytes: int,
        content: Optional[str] = None,
        file_path: Optional[str] = None,
        source_url: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Document:
        """Create a document in Pinecone, or in local SQL when explicitly enabled."""
        owner_id = (user_id or self.user_id or "").strip()
        if not owner_id:
            raise ValueError("user_id is required to create a document")

        logger.info("Creating document record", {
            'document_id': id,
            'filename': filename,
            'document_type': document_type,
            'file_size_bytes': file_size_bytes,
            'has_content': content is not None,
            'user_id': owner_id,
        })
        
        try:
            # Extract content from file if not provided.
            if not content and file_path:
                if document_type.lower() == 'pdf':
                    content = await self._extract_pdf_content(file_path)
                elif document_type.lower() in ['markdown', 'md', 'text', 'txt']:
                    content = await self._extract_markdown_content(file_path)
                else:
                    content = f"Unsupported document type: {document_type}"

            if not self.vector_service.enabled:
                if not self._local_fallback_enabled():
                    raise RuntimeError("Pinecone vector service is required to create documents")
                await self._store_document_metadata(
                    id,
                    filename,
                    document_type,
                    file_size_bytes,
                    file_path,
                    source_url,
                    content=content or "",
                    user_id=owner_id,
                )
                logger.warning(
                    "Created document using the local development fallback",
                    extra={"document_id": id, "user_id": owner_id},
                )
                return Document(
                    id=id,
                    filename=filename,
                    document_type=_coerce_document_type(document_type),
                    content=content or "",
                    uploaded_at=datetime.utcnow(),
                    size_bytes=file_size_bytes,
                    status="uploaded",
                    source_url=source_url,
                )
            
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
                'security_relevant': False,
                'user_id': owner_id,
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
            
            # Store minimal SQL metadata (file_path for delete cleanup only; no content - Pinecone is source of truth)
            await self._store_document_metadata(
                id,
                filename,
                document_type,
                file_size_bytes,
                file_path,
                source_url,
                content=None,
                user_id=owner_id,
            )
            
            logger.info(f"Document created successfully", {
                'document_id': id,
                'filename': filename,
                'document_type': document_type,
                'file_size_bytes': file_size_bytes,
                'storage_type': 'pinecone',
                'user_id': owner_id,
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

    def ensure_integration_catalog_row(
        self,
        *,
        doc_id: str,
        title: str,
        source_url: str,
        document_type_label: str,
        content_for_size: str,
        pinecone_namespace: str,
        user_id: Optional[str] = None,
    ) -> None:
        """
        Ensure a row exists in `documents` so GET /api/documents/indexed can list KB-sourced pages.
        Pinecone namespace is stored in file_path when it starts with 'integrations_' (not a disk path).
        """
        try:
            from app.database import DocumentTable

            sid = str(doc_id)
            if len(sid) > 36:
                logger.warning(
                    "Skipping SQL catalog row: document id longer than 36 characters",
                    extra={"doc_id_prefix": sid[:16]},
                )
                return

            safe_filename = (title or sid)[:255]
            safe_type = (document_type_label or "integration_document")[:64]
            size_b = len((content_for_size or "").encode("utf-8"))
            url = (source_url or "")[:2048]
            ns = (pinecone_namespace or "").strip()[:1024]
            owner_id = (user_id or self.user_id or "").strip() or None

            existing = self.db.query(DocumentTable).filter(DocumentTable.id == sid).first()
            if existing:
                existing.filename = safe_filename
                existing.document_type = safe_type
                existing.size_bytes = size_b
                existing.source_url = url
                existing.file_path = ns
                existing.uploaded_at = datetime.utcnow()
                existing.status = "indexed"
                if owner_id and not existing.user_id:
                    existing.user_id = owner_id
            else:
                self.db.add(
                    DocumentTable(
                        id=sid,
                        filename=safe_filename,
                        document_type=safe_type,
                        content=None,
                        file_path=ns,
                        uploaded_at=datetime.utcnow(),
                        size_bytes=size_b,
                        status="indexed",
                        source_url=url,
                        user_id=owner_id,
                    )
                )
            self.db.commit()
        except Exception as e:
            logger.warning("Failed to ensure integration catalog row for %s: %s", doc_id, e)
            try:
                self.db.rollback()
            except Exception:
                pass

    def _pinecone_namespaces_for_lookup(self, document_id: str) -> Sequence[str]:
        """Order namespaces: SQL hint for integration rows first, then defaults."""
        from app.database import DocumentTable

        base = [
            "documents",
            "confluence-main",
            "url-fetches",
            "default",
        ]
        try:
            row = (
                self.db.query(DocumentTable)
                .filter(DocumentTable.id == document_id)
                .first()
            )
            fp = (row.file_path or "").strip() if row else ""
            if fp.startswith("integrations_"):
                return [fp] + [n for n in base if n != fp]
        except Exception:
            pass
        return base

    async def _store_document_metadata(
        self,
        id: str,
        filename: str,
        document_type: str,
        file_size_bytes: int,
        file_path: Optional[str],
        source_url: Optional[str],
        content: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> None:
        """Store minimal document metadata in SQL (file_path for delete cleanup only). Content is not stored; Pinecone is the index."""
        try:
            from app.database import DocumentTable

            owner_id = (user_id or self.user_id or "").strip() or None
            existing = self.db.query(DocumentTable).filter(DocumentTable.id == id).first()
            if existing:
                existing.filename = filename
                existing.document_type = document_type
                existing.size_bytes = file_size_bytes
                existing.file_path = file_path
                existing.source_url = source_url
                existing.uploaded_at = datetime.utcnow()
                existing.status = "uploaded"
                if owner_id:
                    existing.user_id = owner_id
                # Pinecone-backed records keep content out of SQL. The explicit
                # local fallback passes content so offline/demo development can
                # run without external vector credentials.
                if content is not None:
                    existing.content = content
            else:
                db_document = DocumentTable(
                    id=id,
                    filename=filename,
                    document_type=document_type,
                    size_bytes=file_size_bytes,
                    uploaded_at=datetime.utcnow(),
                    status="uploaded",
                    file_path=file_path,
                    source_url=source_url,
                    content=content,
                    user_id=owner_id,
                )
                self.db.add(db_document)
            self.db.commit()
        except Exception as e:
            logger.error(f"Failed to store minimal metadata for document {id}: {e}")
            # Don't raise - this is non-critical

    async def get_document(self, document_id: str) -> Optional[Document]:
        """Get a document from Pinecone or the explicit local development fallback."""
        try:
            if not self.vector_service.enabled and self._local_fallback_enabled():
                from app.database import DocumentTable

                query = self.db.query(DocumentTable).filter(DocumentTable.id == document_id)
                if self.user_id and self.user_id != "default":
                    query = query.filter(DocumentTable.user_id == self.user_id)
                row = query.first()
                if not row:
                    return None
                return Document(
                    id=row.id,
                    filename=row.filename,
                    document_type=_coerce_document_type(row.document_type),
                    content=row.content,
                    file_path=row.file_path,
                    uploaded_at=row.uploaded_at or datetime.utcnow(),
                    size_bytes=row.size_bytes or 0,
                    status=row.status or "uploaded",
                    source_url=row.source_url,
                )
            namespaces_to_try = list(self._pinecone_namespaces_for_lookup(document_id))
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
                
                metadata = document.get("metadata", {}) if isinstance(document.get("metadata", {}), dict) else {}
                resolved_title = self._resolve_display_title(
                    [
                        document.get("title", ""),
                        metadata.get("page_title", ""),
                        metadata.get("source_title", ""),
                        metadata.get("document_title", ""),
                        metadata.get("filename", ""),
                    ],
                    content=document.get("content", ""),
                    url=document.get("url", ""),
                )
                return Document(
                    id=document.get('id'),
                    filename=resolved_title,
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
                    title_candidates: List[str] = []
                    url = ""
                    document_type = "external_url"
                    created_at = datetime.utcnow().isoformat()
                    
                    for chunk in chunks:
                        combined_content += chunk.get('content', '') + "\n"
                        chunk_metadata = chunk.get("metadata", {}) if isinstance(chunk.get("metadata", {}), dict) else {}
                        title_candidates.extend([
                            chunk.get("title", ""),
                            chunk_metadata.get("page_title", ""),
                            chunk_metadata.get("source_title", ""),
                            chunk_metadata.get("document_title", ""),
                            chunk_metadata.get("filename", ""),
                        ])
                        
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
                    
                    title = self._resolve_display_title(title_candidates, content=combined_content, url=url)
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
                    title_candidates: List[str] = []
                    url = ""
                    created_at = datetime.utcnow().isoformat()
                    
                    for chunk in url_chunks:
                        combined_content += chunk.get('content', '') + "\n"
                        chunk_metadata = chunk.get("metadata", {}) if isinstance(chunk.get("metadata", {}), dict) else {}
                        title_candidates.extend([
                            chunk.get("title", ""),
                            chunk_metadata.get("page_title", ""),
                            chunk_metadata.get("source_title", ""),
                            chunk_metadata.get("document_title", ""),
                            chunk_metadata.get("filename", ""),
                        ])
                        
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
                    
                    title = self._resolve_display_title(title_candidates, content=combined_content, url=url)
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
            
            logger.debug(f"Document {document_id} not found in Pinecone (tried namespaces: {namespaces_to_try})")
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
        """List Pinecone documents or local fallback documents when explicitly enabled."""
        try:
            if not self.vector_service.enabled and self._local_fallback_enabled():
                from app.database import DocumentTable

                query = self.db.query(DocumentTable)
                if self.user_id and self.user_id != "default":
                    query = query.filter(DocumentTable.user_id == self.user_id)
                if document_type:
                    query = query.filter(DocumentTable.document_type == str(document_type))
                rows = query.order_by(DocumentTable.uploaded_at.desc()).offset(skip).limit(limit).all()
                return [
                    Document(
                        id=row.id,
                        filename=row.filename,
                        document_type=_coerce_document_type(row.document_type),
                        content=row.content,
                        file_path=row.file_path,
                        uploaded_at=row.uploaded_at or datetime.utcnow(),
                        size_bytes=row.size_bytes or 0,
                        status=row.status or "uploaded",
                        source_url=row.source_url,
                    )
                    for row in rows
                ]
            results = await self.vector_service.list_documents_page(
                namespace="documents",
                skip=skip,
                limit=limit,
                document_type_filter=document_type,
                user_id_filter=self.user_id or None,
            )
            documents = []
            for result in results:
                doc_type = result.get('metadata', {}).get('document_type', 'unknown')
                created_at_str = result.get('created_at') or ''
                try:
                    uploaded_at = datetime.fromisoformat(created_at_str) if created_at_str else datetime.utcnow()
                except ValueError:
                    try:
                        from email.utils import parsedate_to_datetime
                        uploaded_at = parsedate_to_datetime(created_at_str)
                    except (ValueError, TypeError):
                        uploaded_at = datetime.utcnow()
                documents.append(Document(
                    id=result.get('id'),
                    filename=result.get('title', ''),
                    document_type=doc_type,
                    uploaded_at=uploaded_at,
                    size_bytes=0,
                    status="uploaded",
                    source_url=result.get('url', '')
                ))
            return documents
        except Exception as e:
            logger.error(f"Failed to list documents: {e}", exc_info=True)
            return []

    async def list_all_indexed_documents(
        self,
        skip: int = 0,
        limit: int = 100,
        document_type: Optional[str] = None,
        q: Optional[str] = None,
    ) -> Tuple[List[Document], int]:
        """
        List documents from the `documents` table with one visible row per logical item.

        The table often has multiple rows for the same thing: re-uploads (new UUID each time)
        or the same source URL indexed again. We dedupe by (source_url) when set, else by
        normalized filename, keeping the newest uploaded_at. Reviews/analyses are not listed.
        """
        try:
            from app.database import DocumentTable
            from sqlalchemy import desc, func, or_

            qry = self.db.query(DocumentTable)
            # Tenant isolation: non-empty user_id scopes the catalog.
            if self.user_id and self.user_id != "default":
                qry = qry.filter(DocumentTable.user_id == self.user_id)
            if document_type and str(document_type).strip():
                qry = qry.filter(
                    func.lower(DocumentTable.document_type)
                    == str(document_type).strip().lower()
                )
            qtxt = (q or "").strip()
            if qtxt:
                qpat = f"%{qtxt}%"
                qry = qry.filter(
                    or_(
                        DocumentTable.id.like(qpat),
                        DocumentTable.filename.like(qpat),
                        DocumentTable.source_url.like(qpat),
                    )
                )

            # Newest first, then collapse duplicates that look like the same document
            candidates = qry.order_by(desc(DocumentTable.uploaded_at)).all()
            seen_keys: set = set()
            ordered_ids: List[str] = []
            for row in candidates:
                url = (row.source_url or "").strip()
                if url:
                    key = ("url", url.lower())
                else:
                    name = (row.filename or "").strip().lower()
                    key = ("name", name) if name else ("id", row.id)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                ordered_ids.append(row.id)

            total = len(ordered_ids)
            page_ids = ordered_ids[skip : skip + limit]
            if not page_ids:
                return [], total

            rows = self.db.query(DocumentTable).filter(DocumentTable.id.in_(page_ids)).all()
            order_index = {pid: i for i, pid in enumerate(page_ids)}
            rows.sort(key=lambda r: order_index[r.id])

            documents: List[Document] = []
            for row in rows:
                fp = (row.file_path or "").strip()
                pinecone_ns = (
                    fp if fp.startswith("integrations_") else "documents"
                )
                documents.append(
                    Document(
                        id=row.id,
                        filename=row.filename or row.id,
                        document_type=_coerce_document_type(row.document_type),
                        uploaded_at=row.uploaded_at or datetime.utcnow(),
                        size_bytes=row.size_bytes or 0,
                        status=row.status or "uploaded",
                        source_url=row.source_url or "",
                        metadata={"pinecone_namespace": pinecone_ns},
                    )
                )
            return documents, total
        except Exception as e:
            logger.error(f"Failed to list all indexed documents: {e}", exc_info=True)
            return [], 0

    async def get_document_content(self, document_id: str) -> Optional[str]:
        """Get content from Pinecone or the explicit local development fallback."""
        try:
            if not self.vector_service.enabled and self._local_fallback_enabled():
                from app.database import DocumentTable

                query = self.db.query(DocumentTable).filter(DocumentTable.id == document_id)
                if self.user_id and self.user_id != "default":
                    query = query.filter(DocumentTable.user_id == self.user_id)
                row = query.first()
                return row.content if row and row.content else None
            if not self.vector_service:
                return None
            namespaces = list(self._pinecone_namespaces_for_lookup(document_id))
            # Single-vector document (try hinted namespace first, then documents)
            for namespace in namespaces:
                document = await self.vector_service.get_document_by_id(
                    document_id, namespace=namespace, max_retries=2, retry_delay=0.2
                )
                if document and document.get('content'):
                    return document.get('content', '')
            # Chunked document: try namespaces and combine chunks
            for namespace in namespaces:
                chunks = await self.vector_service.get_document_chunks_by_original_id(
                    document_id, namespace=namespace, max_retries=1, retry_delay=0.1
                )
                if chunks:
                    sorted_chunks = sorted(chunks, key=lambda c: c.get('chunk_index', 0))
                    return "\n".join(c.get('content', '') for c in sorted_chunks).strip() or None
            logger.debug(f"Document content not found in Pinecone for {document_id}")
            return None
        except Exception as e:
            logger.error(f"Failed to get document content {document_id}: {e}", exc_info=True)
            return None

    async def get_document_original_html(self, document_id: str) -> Optional[str]:
        """Extract and return original HTML from document metadata for image processing"""
        try:
            # Get document from Pinecone (integration rows store namespace in file_path)
            document = None
            for namespace in self._pinecone_namespaces_for_lookup(document_id):
                document = await self.vector_service.get_document_by_id(
                    document_id, namespace=namespace, max_retries=1, retry_delay=0.1
                )
                if document:
                    break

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
                pdf_reader = PdfReader(file)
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
        """Delete a document from Pinecone (by id and by chunk metadata) and remove SQL row + file."""
        try:
            from app.document_access import assert_document_access

            if self.user_id and self.user_id != "default":
                assert_document_access(
                    self.db,
                    document_id,
                    user_id=self.user_id,
                    is_superuser=False,
                    require_catalog_row=True,
                )

            if self.vector_service.enabled or not self._local_fallback_enabled():
                namespaces = list(self._pinecone_namespaces_for_lookup(document_id))
                for namespace in namespaces:
                    await self.vector_service.delete_documents([document_id], namespace=namespace)
                    await self.vector_service.delete_documents_by_metadata(
                        namespace=namespace,
                        filter_dict={"original_doc_id": {"$eq": document_id}},
                    )
            # Delete minimal metadata from SQL and physical file
            await self._delete_document_metadata(document_id)
            return True
            
        except Exception as e:
            from fastapi import HTTPException

            if isinstance(e, HTTPException):
                raise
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
