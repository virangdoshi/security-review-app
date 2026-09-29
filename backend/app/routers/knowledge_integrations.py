import asyncio
import base64
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database import DocumentIndexTable, IntegrationStateTable, get_db
from app.integration_scope import ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS
from app.logging_config import get_logger
from app.models import User
from app.rate_limit import limiter
from app.routers.auth import get_current_user
from app.services.auto_analysis_service import AutoAnalysisService
from app.services.knowledge_integrations import (ConfluenceIntegration,
                                                 IntegrationsManager,
                                                 NotionIntegration)
from fastapi import APIRouter, Body, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

logger = get_logger(__name__)

router = APIRouter()

# Document types are configuration (not dummy data) - used for classifying indexed documents
DOCUMENT_TYPES_CONFIG = [
    {"value": "prd", "label": "Prd", "description": "Product Requirements Documents"},
    {"value": "design_doc", "label": "Design Doc", "description": "Technical Design Documents"},
    {"value": "architecture_diagram", "label": "Architecture Diagram", "description": "Architecture Diagrams and Infrastructure Docs"},
    {"value": "technical_spec", "label": "Technical Spec", "description": "Technical Specifications"},
    {"value": "api_doc", "label": "Api Doc", "description": "API Documentation"},
    {"value": "security_policy", "label": "Security Policy", "description": "Security Policies and Guidelines"},
    {"value": "compliance_doc", "label": "Compliance Doc", "description": "Compliance and Regulatory Documents"},
    {"value": "unknown", "label": "Unknown", "description": "Unclassified Documents"},
]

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


def _doc_to_search_result(doc) -> Dict[str, Any]:
    """Normalize KnowledgeDocument (or duck-typed) into UI search result shape."""
    doc_type = getattr(doc, "document_type", None)
    doc_type_val = getattr(doc_type, "value", None) or (
        doc_type if isinstance(doc_type, str) else "unknown"
    )
    return {
        "id": getattr(doc, "id", ""),
        "title": getattr(doc, "title", "Untitled") or "Untitled",
        "content": (getattr(doc, "content", "") or "")[:2000],
        "source_type": getattr(doc, "source_type", "integration"),
        "source_url": getattr(doc, "source_url", "") or "",
        "last_modified": (
            doc.last_modified.isoformat()
            if getattr(doc, "last_modified", None) is not None
            and hasattr(doc.last_modified, "isoformat")
            else str(getattr(doc, "last_modified", "") or "")
        ),
        "tags": list(getattr(doc, "tags", None) or []),
        "document_type": doc_type_val,
        "security_relevance": getattr(doc, "security_relevance", 0) or 0,
        "metadata": {"score": float(getattr(doc, "security_relevance", 0) or 0)},
    }


async def _live_search_user_integrations(
    db: Session,
    user_id: str,
    query: str,
    limit: int,
    integration_filter: Optional[List[str]] = None,
    *,
    include_body: bool = True,
) -> List[Dict[str, Any]]:
    """Search connected Confluence/Notion live (not Pinecone-only).

    Set ``include_body=False`` for UI list/search so providers skip heavy
    body expansion (Notion block crawl / Confluence storage expand).
    """
    from app.credentials_service import UserIntegrationCredentialsService

    results: List[Dict[str, Any]] = []
    allowed = {s.lower() for s in (integration_filter or [])} if integration_filter else None

    for info in UserIntegrationCredentialsService.list_active_integrations(db, user_id):
        slug = (info.get("integration_name") or "").lower()
        itype = (info.get("integration_type") or slug).lower()
        if allowed is not None and slug not in allowed and itype not in allowed:
            continue
        creds = UserIntegrationCredentialsService.get_credentials(db, user_id, slug)
        if not creds:
            continue
        integration = None
        try:
            if itype == "notion" or slug == "notion":
                integration = NotionIntegration()
                if not await integration.authenticate(creds):
                    continue
                docs = await integration.search_documents(
                    query, limit, include_body=include_body
                )
            elif itype == "confluence" or slug == "confluence":
                integration = ConfluenceIntegration(creds.get("base_url", ""))
                if not await integration.authenticate(creds):
                    continue
                docs = await integration.search_documents(
                    query, limit, include_body=include_body
                )
            else:
                continue
            for doc in docs:
                results.append(_doc_to_search_result(doc))
        except Exception as e:
            logger.warning(f"Live search failed for {slug}: {e}")
        finally:
            if integration is not None:
                try:
                    await integration.close()
                except Exception:
                    pass

    results.sort(key=lambda x: x.get("security_relevance", 0), reverse=True)
    return results[:limit]


@router.get("")
async def list_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List the current user's knowledge integrations."""
    try:
        from app.credentials_service import UserIntegrationCredentialsService

        integrations = UserIntegrationCredentialsService.list_active_integrations(
            db, current_user.id
        )
        names = [i["scoped_integration_name"] for i in integrations]
        state_rows = {}
        if names:
            state_rows = {
                row.integration_name: row
                for row in db.query(IntegrationStateTable).filter(
                    IntegrationStateTable.integration_name.in_(names)
                ).all()
            }
        result = []
        for i in integrations:
            slug = i["integration_name"]
            scoped = i["scoped_integration_name"]
            state = state_rows.get(scoped)
            result.append({
                "integration_name": slug,
                "integration_type": i.get("integration_type", "unknown"),
                "connection_status": i.get("connection_status", "unknown"),
                "last_sync": state.last_sync.isoformat() if state and state.last_sync else None,
                "document_count": state.document_count if state is not None else 0,
            })
        return {"integrations": result}
    except Exception as e:
        logger.error(f"Failed to list integrations: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list integrations: {str(e)}")


@router.get("/document-types")
async def get_document_types(
    current_user: User = Depends(get_current_user),
):
    """Return document type configuration (used for classifying documents)."""
    return {"document_types": DOCUMENT_TYPES_CONFIG}


@router.get("/index-stats")
async def get_index_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get index stats from Pinecone vector database (real data only)."""
    try:
        from app.services.vector_service import VectorService

        vector_service = VectorService()
        if not vector_service.enabled:
            error_msg = "Pinecone vector service is required but not enabled"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)

        try:
            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            stats = await vector_service.get_index_stats()
            total_vectors = stats.get("total_vector_count", 0)

            # Shape compatible with frontend (index_statistics)
            return {
                "total_indexed_documents": total_vectors,
                "index_statistics": {
                    "total_documents": total_vectors,
                    "total_integrations": 1,
                    "index_size_mb": None,
                    "integrations": {},
                },
                "per_integration": {},
                "pinecone_stats": {
                    "dimension": stats.get("dimension", 0),
                    "index_fullness": stats.get("index_fullness", 0),
                    "total_vector_count": total_vectors,
                    "namespace_vector_count": stats.get("namespace_vector_count", total_vectors),
                },
                "storage_type": "pinecone_exclusive",
            }

        except Exception as pinecone_error:
            error_msg = f"Could not get Pinecone stats: {pinecone_error}"
            logger.error(error_msg)
            raise HTTPException(status_code=503, detail=error_msg)

    except HTTPException:
        raise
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
async def get_document_suggestions(
    query: str = "",
    limit: int = 10,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Autocomplete suggestions from live Confluence/Notion search."""
    try:
        if not query or len(query) < 2:
            return {"suggestions": []}
        live_timeout = float(os.getenv("LIVE_SEARCH_TIMEOUT_SECONDS", "8"))
        try:
            live = await asyncio.wait_for(
                _live_search_user_integrations(
                    db,
                    current_user.id,
                    query,
                    min(int(limit) if limit else 10, 20),
                    include_body=False,
                ),
                timeout=live_timeout,
            )
        except asyncio.TimeoutError:
            logger.warning(
                f"Document suggestions live search timed out after {live_timeout}s"
            )
            return {"suggestions": []}
        suggestions = [
            {
                "id": r["id"],
                "title": r["title"],
                "content": r.get("content") or "",
                "source_type": r.get("source_type"),
                "source_url": r.get("source_url"),
            }
            for r in live
        ]
        return {"suggestions": suggestions}
    except Exception as e:
        logger.error(f"Error getting document suggestions: {e}")
        return {"suggestions": []}

@router.post("/search")
async def search_documents(
    request: SearchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Search documents across live integrations (Confluence/Notion) and Pinecone."""
    try:
        query = (request.query or "").strip()
        limit = min(int(request.limit or 20), 50)
        live_timeout = float(os.getenv("LIVE_SEARCH_TIMEOUT_SECONDS", "8"))
        try:
            live = await asyncio.wait_for(
                _live_search_user_integrations(
                    db,
                    current_user.id,
                    query,
                    limit,
                    integration_filter=request.integrations,
                    include_body=False,
                ),
                timeout=live_timeout,
            )
        except asyncio.TimeoutError:
            logger.warning(f"Integration search timed out after {live_timeout}s")
            return []
        return live[:limit]
    except Exception as e:
        error_msg = f"Integration search failed: {e}"
        logger.error(error_msg)
        raise HTTPException(status_code=503, detail=error_msg)

@router.post("/{integration_name}/connect")
@limiter.limit("20/minute")
async def connect_integration(
    request: Request,
    integration_name: str,
    credentials: IntegrationCredentials,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Connect an integration: validate credentials then store encrypted for the user."""
    try:
        from app.credentials_service import UserIntegrationCredentialsService

        slug = integration_name.strip().lower()
        if slug not in ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported integration: {integration_name}. "
                f"Allowed: {', '.join(sorted(ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS))}",
            )

        payload = (
            credentials.model_dump()
            if hasattr(credentials, "model_dump")
            else credentials.dict()
        )
        creds_dict = dict(payload.get("credentials") or {})
        if payload.get("config"):
            for k, v in (payload["config"] or {}).items():
                if v is not None and v != "":
                    creds_dict[k] = v
        integration_type = (payload.get("integration_type") or slug).strip().lower()

        # Validate credentials against the provider before persisting
        if slug == "confluence":
            integration = ConfluenceIntegration(base_url=creds_dict.get("base_url") or "")
        elif slug == "notion":
            integration = NotionIntegration()
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported integration: {slug}")

        auth_ok = await integration.authenticate(creds_dict)
        try:
            if hasattr(integration, "close"):
                await integration.close()
        except Exception:
            pass

        if not auth_ok:
            UserIntegrationCredentialsService.update_connection_status(
                db, current_user.id, slug, "failed"
            )
            raise HTTPException(
                status_code=400,
                detail="Invalid credentials — could not authenticate with the provider.",
            )

        ok = UserIntegrationCredentialsService.store_credentials(
            db,
            current_user.id,
            slug,
            integration_type,
            creds_dict,
        )
        if not ok:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to save credentials for {slug}",
            )

        UserIntegrationCredentialsService.update_connection_status(
            db, current_user.id, slug, "connected"
        )
        logger.info(f"User {current_user.id} connected integration {slug}")

        return {
            "success": True,
            "message": f"Successfully connected to {slug}",
            "integration_name": slug,
            "connection_status": "connected",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to connect to {integration_name}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to connect to {integration_name}: {str(e)}"
        )


@router.delete("/{integration_name}")
async def disconnect_integration(
    integration_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Disconnect a knowledge integration and deactivate stored credentials."""
    from app.credentials_service import UserIntegrationCredentialsService
    from app.database import IntegrationStateTable
    from app.integration_scope import scoped_integration_name

    slug = integration_name.strip().lower()
    if slug not in ALLOWED_KNOWLEDGE_INTEGRATION_SLUGS:
        raise HTTPException(status_code=400, detail=f"Unsupported integration: {slug}")

    ok = UserIntegrationCredentialsService.delete_credentials(db, current_user.id, slug)
    if not ok:
        raise HTTPException(status_code=404, detail=f"Integration {slug} not found")

    scoped = scoped_integration_name(current_user.id, slug)
    state = (
        db.query(IntegrationStateTable)
        .filter(IntegrationStateTable.integration_name == scoped)
        .first()
    )
    if state:
        state.is_active = False
        state.sync_status = "disconnected"
        db.commit()

    return {"success": True, "integration_name": slug, "message": f"Disconnected {slug}"}


@router.get("/{integration_name}/spaces")
async def get_integration_spaces(
    integration_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List Confluence spaces or Notion databases for scope selection."""
    try:
        from app.credentials_service import UserIntegrationCredentialsService

        slug = integration_name.strip().lower()
        creds = UserIntegrationCredentialsService.get_credentials(db, current_user.id, slug)
        if not creds:
            raise HTTPException(status_code=404, detail=f"Integration {integration_name} not found")

        if slug == "confluence":
            integration = ConfluenceIntegration(base_url=creds.get("base_url") or "")
        elif slug == "notion":
            integration = NotionIntegration()
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported integration: {slug}")

        if not await integration.authenticate(creds):
            raise HTTPException(status_code=401, detail=f"{slug} authentication failed")
        spaces = await integration.list_spaces()
        try:
            if hasattr(integration, "close"):
                await integration.close()
        except Exception:
            pass

        return {
            "integration_name": slug,
            "spaces": spaces,
            "total": len(spaces),
            "selected_spaces": creds.get("selected_spaces") or creds.get("selected_databases") or [],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get spaces for {integration_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get spaces: {str(e)}")


@router.put("/{integration_name}/spaces")
async def update_integration_spaces(
    integration_name: str,
    selected_spaces: List[str] = Body(..., embed=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update selected spaces/databases and kick off a background reindex for that integration."""
    try:
        from app.credentials_service import UserIntegrationCredentialsService
        from app.services.indexing_service import IndexingService

        slug = integration_name.strip().lower()
        ok = UserIntegrationCredentialsService.update_space_preferences(
            db, current_user.id, slug, selected_spaces or []
        )
        if not ok:
            raise HTTPException(
                status_code=404,
                detail=f"Integration {integration_name} not found or update failed",
            )

        # Reindex in-process so search/KB pick up the new scope without waiting for restart
        from app.services.task_queue import enqueue

        enqueue(
            lambda: IndexingService.perform_startup_indexing(),
            name=f"reindex:{slug}",
        )
        return {
            "success": True,
            "integration_name": slug,
            "spaces": selected_spaces,
            "reindex_started": True,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update spaces for {integration_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update spaces: {str(e)}")


@router.get("/engineering-documents")
async def get_engineering_documents(
    query: str = "",
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List/search engineering docs: SQL index, bounded live search, then Pinecone.

    Must stay under the Next.js rewrite proxy budget (~30s) so the Documents UI
    does not fail with a 500/Failed to fetch on page load.
    """
    try:
        from app.credentials_service import UserIntegrationCredentialsService
        from app.services.vector_service import VectorService

        search_limit = min(int(limit) if limit else 20, 50)
        search_query = (query or "").strip()
        live_timeout = float(os.getenv("LIVE_SEARCH_TIMEOUT_SECONDS", "8"))

        unique_results: List[Dict[str, Any]] = []
        seen_ids: set = set()

        def _add(item: Dict[str, Any]) -> None:
            doc_id = item.get("id", "")
            if doc_id and doc_id not in seen_ids:
                seen_ids.add(doc_id)
                unique_results.append(item)

        # Fast path: local SQL index (avoids waiting on Notion/Confluence body crawl)
        try:
            q = db.query(DocumentIndexTable).filter(DocumentIndexTable.is_active == True)  # noqa: E712
            if search_query:
                like = f"%{search_query}%"
                q = q.filter(DocumentIndexTable.title.ilike(like))
            rows = (
                q.order_by(DocumentIndexTable.last_updated.desc())
                .limit(search_limit)
                .all()
            )
            for row in rows:
                _add(_doc_index_row_to_result(row))
        except Exception as sql_err:
            logger.debug(f"DocumentIndexTable fast path skipped: {sql_err}")

        # Live provider search (metadata-only) with hard timeout
        if len(unique_results) < search_limit:
            try:
                live = await asyncio.wait_for(
                    _live_search_user_integrations(
                        db,
                        current_user.id,
                        search_query,
                        search_limit,
                        include_body=False,
                    ),
                    timeout=live_timeout,
                )
                for item in live:
                    _add(item)
                    if len(unique_results) >= search_limit:
                        break
            except asyncio.TimeoutError:
                logger.warning(
                    f"Live engineering-documents search timed out after {live_timeout}s"
                )
            except Exception as live_err:
                logger.warning(f"Live engineering-documents search failed: {live_err}")

        # Secondary: Pinecone semantic hits (indexed corpus)
        vector_service = VectorService()
        if vector_service.enabled and len(unique_results) < search_limit:
            pinecone_query = (
                search_query
                if search_query
                else "technical document architecture design"
            )
            namespaces = ["documents", "confluence-main", "url-fetches", "default"]
            for i in UserIntegrationCredentialsService.list_active_integrations(
                db, current_user.id
            ):
                namespaces.append(f"integrations_{i['scoped_integration_name']}")
            for namespace in namespaces:
                try:
                    results = await vector_service.search_similar(
                        query=pinecone_query,
                        top_k=search_limit,
                        namespace=namespace,
                    )
                except Exception as ns_error:
                    logger.debug(f"Failed to search namespace {namespace}: {ns_error}")
                    continue
                for result in results:
                    doc_id = result.get("id", "")
                    if "_chunk_" in doc_id:
                        doc_id = doc_id.rsplit("_chunk_", 1)[0]
                    if not doc_id or doc_id in seen_ids:
                        continue
                    seen_ids.add(doc_id)
                    unique_results.append(
                        {
                            "id": doc_id,
                            "title": result.get("title", "Untitled"),
                            "content": result.get("content", ""),
                            "source_type": result.get("source_type", "integration"),
                            "source_url": result.get("url", ""),
                            "last_modified": result.get("created_at", ""),
                            "tags": [],
                            "document_type": result.get("document_type", "unknown"),
                            "security_relevance": 0,
                            "metadata": {"score": result.get("score", 0.0)},
                        }
                    )
                    if len(unique_results) >= search_limit:
                        break
                if len(unique_results) >= search_limit:
                    break

        unique_results = unique_results[:search_limit]
        return {"results": unique_results, "total": len(unique_results)}
    except Exception as e:
        logger.error(f"Engineering documents search failed: {e}", exc_info=True)
        return {"results": [], "total": 0}

def _allow_confluence_env_credential_fallback() -> bool:
    return os.getenv("ALLOW_CONFLUENCE_ENV_CREDENTIAL_FALLBACK", "false").lower() == "true"


def _allow_notion_env_credential_fallback() -> bool:
    return os.getenv("ALLOW_NOTION_ENV_CREDENTIAL_FALLBACK", "false").lower() == "true"


async def _ingest_fetched_document_and_start_analysis(
    *,
    db: Session,
    user_id: str,
    title: str,
    content: str,
    url: str,
    document_id: Optional[str] = None,
    source_type: str = "document",
    document_type: str = "external_url",
    extra_fields: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Index a URL-fetched document (Pinecone + SQL metadata) and start auto-analysis.
    Shared by Confluence and Notion fetch paths so analysis can load by document_id.
    """
    from app.database import DocumentTable
    from app.services.vector_service import VectorService

    doc_id = document_id or str(uuid.uuid4())
    document: Dict[str, Any] = {
        "id": doc_id,
        "title": title,
        "content": content,
        "url": url,
        "source_url": url,
        "source_type": source_type,
        "type": document_type,
        "metadata": {
            "content_length": len(content or ""),
            "source_type": source_type,
        },
    }
    if extra_fields:
        document.update(extra_fields)

    try:
        vector_service = VectorService()
        if vector_service.enabled and vector_service.index:
            doc_data = {
                "id": doc_id,
                "content": content,
                "source": "url_fetch",
                "source_type": source_type,
                "title": title,
                "url": url,
                "created_at": datetime.utcnow().isoformat(),
                "document_type": document_type,
            }
            result = await vector_service.process_and_ingest_document(
                doc_data,
                namespace="documents",
                process_images=False,
                confluence_client=None,
                pinecone_index=vector_service.index,
                verify=False,
            )
            if not result.get("success"):
                err = result.get("error", "Pinecone ingest failed")
                raise RuntimeError(err)
            logger.info(f"URL-fetched document indexed in Pinecone: {doc_id}")
        else:
            raise RuntimeError("Pinecone vector service not available")
    except Exception as ingest_error:
        logger.warning(f"Failed to index URL-fetched document in Pinecone: {ingest_error}")
        document["auto_analysis"] = {
            "started": False,
            "error": str(ingest_error),
            "message": "Document fetched but could not be indexed (Pinecone); analysis not started.",
        }
        return {"document": document, "auto_analysis": document["auto_analysis"]}

    try:
        new_document = DocumentTable(
            id=doc_id,
            filename=title,
            content=None,
            file_path=url,
            document_type=document_type,
            uploaded_at=datetime.utcnow(),
            size_bytes=len((content or "").encode("utf-8")),
            status="uploaded",
            source_url=url,
            user_id=str(user_id) if user_id else None,
        )
        db.add(new_document)
        db.commit()
    except Exception as db_error:
        logger.warning(f"Failed to store minimal SQL metadata for URL document {doc_id}: {db_error}")
        db.rollback()
        document["auto_analysis"] = {
            "started": False,
            "error": str(db_error),
            "message": (
                "Document indexed in Pinecone but catalog save failed; "
                "analysis not started (tenancy requires SQL ownership)."
            ),
        }
        return {"document": document, "auto_analysis": document["auto_analysis"]}

    try:
        auto_analysis = await AutoAnalysisService.start_auto_analysis(
            document_id=doc_id,
            document_title=title,
            db_session=db,
            analysis_type="security_review",
            user_id=str(user_id),
        )
        logger.info(f"Auto-analysis started for document {doc_id}: {auto_analysis}")
        document["auto_analysis"] = auto_analysis
    except Exception as analysis_error:
        logger.warning(f"Failed to auto-start analysis for document: {analysis_error}")
        document["auto_analysis"] = {
            "started": False,
            "error": str(analysis_error),
            "message": "Document fetched and indexed but analysis failed to start",
        }

    return {"document": document, "auto_analysis": document.get("auto_analysis", {})}


# Add the main fetch-document-by-url function
@router.post("/fetch-document-by-url")
async def fetch_document_by_url(
    request: FetchDocumentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Fetch a document from a URL and convert it for analysis (requires auth for Confluence)."""
    logger.info(f"🔍 fetch-document-by-url called with request: {request}")
    try:
        # Get URL from request body
        url = request.url
        logger.info(f"🔍 Extracted URL: {url}")
        if not url:
            raise HTTPException(status_code=400, detail="URL is required")
        
        # Validate URL
        from urllib.parse import urlparse
        import re
        parsed_url = urlparse(url)
        if not parsed_url.scheme or not parsed_url.netloc:
            raise HTTPException(status_code=400, detail="Invalid URL format")

        # Notion URL handling (parity with Confluence fetch).
        # Covers notion.so, notion.site, and app.notion.com / www.notion.com share links.
        host = parsed_url.netloc.lower()
        is_notion_url = (
            "notion.so" in host
            or "notion.site" in host
            or host == "notion.com"
            or host.endswith(".notion.com")
        )
        if is_notion_url:
            from app.credentials_service import UserIntegrationCredentialsService

            page_id = None
            # 32 hex chars at end of path (with or without dashes)
            m = re.search(
                r"([0-9a-fA-F]{32}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})",
                parsed_url.path,
            )
            if m:
                raw = m.group(1).replace("-", "")
                page_id = (
                    f"{raw[0:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:32]}"
                )
            if not page_id:
                raise HTTPException(
                    status_code=400,
                    detail="Could not parse Notion page ID from URL",
                )

            notion_creds = UserIntegrationCredentialsService.get_credentials(
                db, current_user.id, "notion"
            )
            if not notion_creds or not notion_creds.get("api_key"):
                if _allow_notion_env_credential_fallback():
                    env_key = os.getenv("NOTION_API_KEY")
                    if env_key:
                        notion_creds = {"api_key": env_key}
                        logger.info(
                            "Using Notion API key from environment "
                            "(ALLOW_NOTION_ENV_CREDENTIAL_FALLBACK)"
                        )
                    else:
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                "Connect Notion in Settings before fetching Notion URLs "
                                "(or set NOTION_API_KEY with ALLOW_NOTION_ENV_CREDENTIAL_FALLBACK)"
                            ),
                        )
                else:
                    raise HTTPException(
                        status_code=400,
                        detail="Connect Notion in Settings before fetching Notion URLs",
                    )

            notion = NotionIntegration()
            if not await notion.authenticate(notion_creds):
                raise HTTPException(status_code=401, detail="Notion authentication failed")
            doc = await notion.get_document(page_id)
            try:
                await notion.close()
            except Exception:
                pass
            if not doc:
                raise HTTPException(
                    status_code=404,
                    detail="Notion page not found or not shared with your integration",
                )
            # Ingest + auto-analysis (parity with Confluence URL fetch) so /analysis?documentId= works
            ingested = await _ingest_fetched_document_and_start_analysis(
                db=db,
                user_id=str(current_user.id),
                title=doc.title or "Notion page",
                content=doc.content or "",
                url=doc.source_url or url,
                document_id=doc.id,
                source_type="notion",
                document_type="notion",
            )
            document = ingested["document"]
            return {
                "success": True,
                "document": {
                    "id": document["id"],
                    "title": document["title"],
                    "content": document.get("content") or doc.content or "",
                    "source_url": document.get("source_url") or doc.source_url or url,
                    "source_type": "notion",
                },
                "auto_analysis": ingested.get("auto_analysis") or {},
            }
        
        # Special handling for Confluence URLs
        headers = {}
        is_confluence_url = False
        
        # Check if this is a Confluence URL
        logger.info(f"🔍 Checking URL for Confluence detection: {url}")
        logger.info(f"🔍 URL parts - netloc: '{parsed_url.netloc}', path: '{parsed_url.path}'")
        
        if ('confluence' in parsed_url.netloc.lower() or 
            'atlassian.net' in parsed_url.netloc.lower() or
            '/wiki/' in parsed_url.path or
            '/pages/' in parsed_url.path):
            is_confluence_url = True
            logger.info(f"✅ Detected Confluence URL: {url}")
            
            # Try to get Confluence credentials for the current user (stored in Settings)
            logger.info("Attempting to retrieve Confluence credentials for user")
            from app.credentials_service import UserIntegrationCredentialsService

            try:
                confluence_creds = UserIntegrationCredentialsService.get_credentials(
                    db, current_user.id, "confluence"
                )

                if confluence_creds and "username" in confluence_creds and "api_token" in confluence_creds:
                    username = confluence_creds["username"]
                    api_token = confluence_creds["api_token"]
                    auth_string = f"{username}:{api_token}"
                    headers["Authorization"] = (
                        f"Basic {base64.b64encode(auth_string.encode()).decode()}"
                    )
                    logger.info("Added authentication from user Confluence integration")
                elif _allow_confluence_env_credential_fallback():
                    confluence_username = os.getenv("CONFLUENCE_USERNAME")
                    confluence_api_token = os.getenv("CONFLUENCE_API_TOKEN")
                    if confluence_username and confluence_api_token:
                        auth_string = f"{confluence_username}:{confluence_api_token}"
                        headers["Authorization"] = (
                            f"Basic {base64.b64encode(auth_string.encode()).decode()}"
                        )
                        logger.info("Added authentication from environment (ALLOW_CONFLUENCE_ENV_CREDENTIAL_FALLBACK)")
                    else:
                        logger.warning("No Confluence credentials for user and env fallback not configured")
                else:
                    logger.warning(
                        "No Confluence credentials for user; set integration in Settings or "
                        "ALLOW_CONFLUENCE_ENV_CREDENTIAL_FALLBACK=true for dev-only env fallback"
                    )
            except Exception as e:
                logger.error(f"Could not get Confluence credentials: {e}")
        
        # Fetch the document
        logger.info(f"🌐 Starting HTTP request to fetch URL: {url}")
        logger.info(f"🔐 Request headers: {list(headers.keys())}")
        logger.info(f"🔐 Has Authorization header: {'Authorization' in headers}")
        if 'Authorization' in headers:
            logger.info(f"🔐 Authorization header preview: {headers['Authorization'][:20]}...")
        
        import aiohttp
        try:
            fetch_timeout = float(os.getenv("URL_FETCH_TIMEOUT_SECONDS", "45"))
        except (TypeError, ValueError):
            fetch_timeout = 45.0
        async with aiohttp.ClientSession() as session:
            logger.info(f"✅ Created aiohttp session, making request...")
            logger.info(f"📡 Request details - URL: {url}, Timeout: {fetch_timeout}s, Headers: {len(headers)}")

            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=fetch_timeout), headers=headers) as response:
                    logger.info(f"📡 Got response with status: {response.status}")
                    logger.info(f"📡 Response headers: {dict(response.headers)}")
                    logger.info(f"📡 Content-Type: {response.headers.get('content-type', 'Not specified')}")
                    logger.info(f"📡 Content-Length: {response.headers.get('content-length', 'Not specified')}")
                    
                    if response.status != 200:
                        # Log response body for debugging
                        response_text = await response.text()
                        logger.error(f"❌ HTTP request failed with status {response.status}")
                        logger.error(f"❌ Response body (first 500 chars): {response_text[:500]}")
                        
                        # Check if it's a login page (authentication failure)
                        if 'login' in response_text.lower() or 'sign in' in response_text.lower():
                            logger.error(f"❌ Authentication failed - got login page")
                            logger.error(f"❌ This suggests the credentials are invalid or expired")
                        elif 'access denied' in response_text.lower() or 'forbidden' in response_text.lower():
                            logger.error(f"❌ Access denied - permissions issue")
                        elif 'not found' in response_text.lower():
                            logger.error(f"❌ Page not found - URL might be incorrect")
                        
                        raise HTTPException(
                            status_code=response.status, 
                            detail=f"Failed to fetch URL: {response.status}"
                        )
                    
                    content_type = response.headers.get('content-type', '').lower()
                    logger.info(f"📄 Content type detected: {content_type}")
                    
                    # Initialize content variable
                    content = None
                    
                    if 'html' in content_type:
                        logger.info(f"📄 HTML content detected, processing...")
                        # Read content with progress logging for large files
                        content = await response.text()
                        logger.info(f"📄 Read {len(content)} characters of content")

                        def _looks_like_auth_page(text: str) -> bool:
                            lower = (text or "").lower()
                            # Atlassian often serves 200 OK login/SSO pages when auth is missing.
                            auth_markers = (
                                "log in with atlassian",
                                "login with atlassian",
                                "atlassian account",
                                "sign in",
                                "log in",
                                "id.atlassian.com",
                                "continue with google",
                                "continue with microsoft",
                                "two-step verification",
                                "forgot your password",
                                "javascript is disabled",
                            )
                            return any(m in lower for m in auth_markers)

                        # Check if it's a login/auth page
                        if _looks_like_auth_page(content):
                            logger.error("❌ Authentication failed - received auth/login page instead of content")
                            logger.error(f"❌ First 400 chars of content: {content[:400]}")
                            raise HTTPException(
                                status_code=401,
                                detail=(
                                    "Authentication failed - received Atlassian login/auth page "
                                    "instead of the requested document. Check Confluence credentials/session."
                                ),
                            )
                        
                        # Look for page title to confirm we got the right content
                        if 'design doc' in content.lower() or 'microservices' in content.lower():
                            logger.info(f"✅ Content appears to be the correct document (found keywords)")
                        else:
                            logger.warning(f"⚠️ Content may not be the expected document")
                            logger.warning(f"⚠️ First 200 chars: {content[:200]}")
                    else:
                        # For non-HTML content, read it as text
                        content = await response.text()
                        logger.info(f"📄 Read {len(content)} characters of {content_type} content")
                    
                    logger.info(f"✅ Successfully fetched and processed content from {url}")
                    
                    # Process HTML content properly
                    import html2text
                    from bs4 import BeautifulSoup
                    
                    # Parse HTML and extract content
                    soup = BeautifulSoup(content, 'html.parser')
                    
                    # Remove script and style elements
                    for script in soup(["script", "style", "nav", "header", "footer"]):
                        script.decompose()
                    
                    # Extract title
                    title = "Confluence Document"
                    title_selectors = [
                        '.page-title',
                        '.content-title',
                        '#title-text',
                        '.wiki-title',
                        'h1.page-title'
                    ]
                    
                    for selector in title_selectors:
                        title_elem = soup.select_one(selector)
                        if title_elem:
                            title = title_elem.get_text().strip()
                            break
                    
                    # If no title found, try HTML title tag
                    if title == "Confluence Document" and soup.title:
                        title = soup.title.get_text().strip()

                    # Secondary auth-page guard using extracted title/body text.
                    title_l = (title or "").lower()
                    text_probe = soup.get_text(" ", strip=True)[:3000].lower()
                    auth_title_markers = (
                        "log in with atlassian account",
                        "login with atlassian account",
                        "sign in to continue",
                        "log in",
                        "sign in",
                    )
                    if any(m in title_l for m in auth_title_markers) or any(
                        m in text_probe for m in auth_title_markers
                    ):
                        logger.error("❌ Authentication failed - extracted title/body indicates login page")
                        logger.error(f"❌ Extracted title: {title}")
                        raise HTTPException(
                            status_code=401,
                            detail=(
                                "Authentication failed - fetched page appears to be Atlassian login page "
                                f"(title: '{title}')."
                            ),
                        )
                    
                    # Convert to text
                    h = html2text.HTML2Text()
                    h.ignore_links = False
                    h.ignore_images = False
                    h.ignore_emphasis = False
                    h.body_width = 0
                    h.unicode_snob = True
                    h.mark_code = True
                    
                    text_content = h.handle(str(soup))
                    
                    # Return processed document with auto-analysis
                    document = {
                        "title": title,
                        "content": text_content,
                        "url": url,
                        "type": "confluence_page",
                        "source": "confluence_integration",
                        "metadata": {
                            "content_type": content_type,
                            "content_length": len(text_content),
                            "is_confluence": is_confluence_url,
                            "extraction_method": "html2text"
                        }
                    }
                    
                    # Ingest to Pinecone first (required for list/get/content and auto-analysis)
                    document_id = str(uuid.uuid4())
                    document["id"] = document_id
                    try:
                        from app.services.vector_service import VectorService
                        from app.database import DocumentTable

                        vector_service = VectorService()
                        if vector_service.enabled and vector_service.index:
                            doc_data = {
                                "id": document_id,
                                "content": text_content,
                                "source": "url_fetch",
                                "source_type": "document",
                                "title": title,
                                "url": url,
                                "created_at": datetime.utcnow().isoformat(),
                                "document_type": "external_url",
                            }
                            result = await vector_service.process_and_ingest_document(
                                doc_data,
                                namespace="documents",
                                process_images=False,
                                confluence_client=None,
                                pinecone_index=vector_service.index,
                                verify=False,
                            )
                            if not result.get("success"):
                                err = result.get("error", "Pinecone ingest failed")
                                raise RuntimeError(err)
                            logger.info(f"URL-fetched document indexed in Pinecone: {document_id}")
                        else:
                            raise RuntimeError("Pinecone vector service not available")
                    except Exception as ingest_error:
                        logger.warning(f"Failed to index URL-fetched document in Pinecone: {ingest_error}")
                        document["auto_analysis"] = {
                            "started": False,
                            "error": str(ingest_error),
                            "message": "Document fetched but could not be indexed (Pinecone); analysis not started.",
                        }
                        return {"document": document, "auto_analysis": document.get("auto_analysis", {})}

                    # Minimal SQL row (file_path/url for reference; no content - Pinecone is source of truth)
                    try:
                        new_document = DocumentTable(
                            id=document_id,
                            filename=title,
                            content=None,
                            file_path=url,
                            document_type="external_url",
                            uploaded_at=datetime.utcnow(),
                            size_bytes=len(text_content.encode("utf-8")),
                            status="uploaded",
                            source_url=url,
                            user_id=str(current_user.id),
                        )
                        db.add(new_document)
                        db.commit()
                    except Exception as db_error:
                        logger.warning(f"Failed to store minimal SQL metadata for URL document {document_id}: {db_error}")
                        db.rollback()
                        document["auto_analysis"] = {
                            "started": False,
                            "error": str(db_error),
                            "message": (
                                "Document indexed in Pinecone but catalog save failed; "
                                "analysis not started (tenancy requires SQL ownership)."
                            ),
                        }
                        return {
                            "document": document,
                            "auto_analysis": document["auto_analysis"],
                        }

                    # Start auto-analysis (document content is now in Pinecone)
                    try:
                        auto_analysis = await AutoAnalysisService.start_auto_analysis(
                            document_id=document_id,
                            document_title=title,
                            db_session=db,
                            analysis_type="security_review",
                            user_id=str(current_user.id),
                        )
                        logger.info(f"Auto-analysis started for document {document_id}: {auto_analysis}")
                        document["auto_analysis"] = auto_analysis
                    except Exception as analysis_error:
                        logger.warning(f"Failed to auto-start analysis for document: {analysis_error}")
                        document["auto_analysis"] = {
                            "started": False,
                            "error": str(analysis_error),
                            "message": "Document fetched and indexed but analysis failed to start",
                        }

                    return {"document": document, "auto_analysis": document.get("auto_analysis", {})}
                    
            except asyncio.TimeoutError:
                logger.error(f"❌ Request timeout after {fetch_timeout} seconds for URL: {url}")
                raise HTTPException(
                    status_code=408,
                    detail=(
                        f"Request timeout - URL took longer than {fetch_timeout:.0f}s to respond. "
                        "Increase URL_FETCH_TIMEOUT_SECONDS if the source is slow."
                    ),
                )
            except aiohttp.ClientError as e:
                logger.error(f"❌ HTTP client error: {e}")
                logger.error(f"❌ URL: {url}")
                logger.error(f"❌ Headers used: {headers}")
                raise HTTPException(status_code=500, detail=f"HTTP client error: {str(e)}")
            except Exception as e:
                logger.error(f"❌ Unexpected error during HTTP request: {e}")
                logger.error(f"❌ Error type: {type(e).__name__}")
                import traceback
                logger.error(f"❌ Traceback: {traceback.format_exc()}")
                raise
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"Unexpected error in fetch-document-by-url: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Error fetching document: {str(e)}")
