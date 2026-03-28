# Double-check: Pinecone as primary index

## Verified correct

- **Vector service**
  - `list_vector_ids`: Uses `list_paginated` (or `list`) when available; returns `[]` when disabled or on error. Handles response shape (vectors list, pagination token).
  - `list_documents_page`: Fetches in batches, deduplicates by `original_doc_id`, sorts by `created_at`, applies `document_type_filter`, returns page with id/title/url/created_at/metadata.
  - `upsert_analysis` / `search_analyses`: Namespace `analyses`; metadata is string values (Pinecone-safe).

- **Document service**
  - `get_document`: Pinecone only (namespaces + chunk fallback). No SQL. Returns `None` when not found.
  - `get_document_content`: Pinecone only (single-vector then chunk reassembly). No SQL.
  - `list_documents`: Uses `list_documents_page` only. No SQL.
  - `_store_document_metadata`: Writes minimal fields; does **not** set `content` (Pinecone is content store).
  - `create_document`: Calls `_store_document_metadata(..., content=None)`.

- **Documents router**
  - `GET /documents` and `GET /`: Both use `DocumentService.list_documents` (Pinecone). No direct `DocumentTable` for list.
  - `GET /{document_id}` and content/summary/delete: Use `DocumentService` (Pinecone-backed).
  - `PUT /{document_id}/source-url`: Uses `doc_service.get_document` for existence; updates Pinecone only (no SQL sync).

- **Analysis**
  - Analyze endpoint: Verifies document with `DocumentService.get_document()` (Pinecone); 404 if not found. No SQL requirement for document existence.
  - Analysis save: After SQL commit, calls `vector_service.upsert_analysis` (non-blocking).
  - Analysis delete: Calls `vector_service.delete_documents([analysis_id], namespace="analyses")` before SQL delete.
  - `GET /api/analysis/search`: Uses `search_analyses` then loads full analysis from SQL by id.

- **No document list/get/content from SQL**
  - Primary paths use Pinecone only. `get_document_metadata_sql` and `get_document_content_sql` have been removed.

## Fixes applied during double-check

1. **Document delete for chunked docs**  
   Chunked documents use vector IDs like `{source}_chunk_{i}`; `delete_documents([document_id])` only removes a vector whose id equals the document UUID (single-vector case). We added `delete_documents_by_metadata(namespace, filter_dict)` and call it with `original_doc_id == document_id` so chunks can be removed when the Pinecone SDK supports filter-based delete. If the SDK does not support it, the call logs and returns False; the SQL row and file are still removed.

2. **Analysis router document title**  
   For consistency with Pinecone as index, document title for the analyze flow is taken from the already-fetched `document` (from `doc_service.get_document`) when available, instead of SQL-first. Avoids generic "Document {id}" for documents that exist only in Pinecone.

## Notes (no code change)

- **list_vector_ids**: Works only when the Pinecone index supports list (e.g. serverless). If the index does not support it, listing returns `[]`. Pagination token is read from `pagination.next`, `pagination.pagination_token`, or top-level `pagination_token` for SDK compatibility.
- **Chunk vector IDs (pre-existing)**: In `upsert_documents`, chunk vector IDs use `source` (e.g. `"document_upload"`) so multiple uploaded documents can share the same chunk IDs. Making chunk IDs unique per document (e.g. include `doc_id`) would require a change in `vector_service.upsert_documents` / `process_and_ingest_document`.
- **Analysis service document title**: `get_analysis` and `list_analyses` resolve document title from analysis metadata first, then from Pinecone via `document_service.get_document` (no SQL).
- **Analysis run (run_analysis)**: Uses `document_service.get_document(document_id)` for document metadata (Pinecone). Content from `document_service.get_document_content` (Pinecone).
- **Knowledge service**: Document count for list_knowledge_sources_with_relations is no longer from SQL; when not including documents, `document_count` is set to 0 (Pinecone-only index).

---

## Fixed: fetch-document-by-url (Confluence/HTML path)

**Location**: [routers/knowledge_integrations.py](backend/app/routers/knowledge_integrations.py) ~lines 666–696.

**What happens**: The “fetch document by URL” flow (Confluence/HTML) creates a new document with a UUID, inserts a row into `DocumentTable` with full `content`, and starts auto-analysis. It does **not** call Pinecone ingest.

**Why it breaks**: Document content is now read only from Pinecone (`get_document_content`). Auto-analysis uses `get_document_content(document_id)` and then the background analysis does too. With no Pinecone ingest, content is always `None`, so analysis fails with “Could not extract document content”.

**Fix**: After creating the `DocumentTable` row (or instead of storing full content there), ingest the document into Pinecone so list/get/content work and analysis can run:

1. Call `vector_service.process_and_ingest_document(...)` with `id=document_id`, `content=text_content`, `title=title`, `url=url`, and the same metadata, namespace `"documents"`.
2. Optionally create/update the SQL row with `content=None` and use it only for minimal metadata (e.g. `file_path`/url), consistent with the rest of the app.

Until this is done, “fetch document by URL” + auto-analysis will fail for documents that are only written to SQL.
