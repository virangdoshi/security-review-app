# Notion Integration Guide

The Notion integration provides access to your workspace knowledge base for security analysis context, and can publish analysis reports back to Notion.

## Capabilities

| Capability | Status |
|------------|--------|
| Connect with internal integration secret | Yes (per-user, encrypted) |
| List / select databases (scope) | Yes |
| Search and index pages into the knowledge base | Yes |
| Fetch a page by Notion URL into review flow | Yes |
| Use Notion content as internal KB grounding | Yes |
| Save analysis report as a Notion page | Yes |
| OAuth / public Notion app | Not supported (use internal integration) |
| Webhooks / incremental sync | Not implemented |

## Setup

### 1. Create an internal integration

1. Open [Notion integrations](https://www.notion.so/my-integrations).
2. Create a new integration (e.g. "Security Review Assistant").
3. Capabilities: **Read content** (and **Insert content** if you will use Save to Notion).
4. Copy the secret (starts with `secret_`).

### 2. Share databases and pages

Notion only exposes content shared with the integration:

1. Open each database or parent page you need.
2. Share → invite your integration → grant access.
3. Children inherit access from shared parents.

### 3. Connect in the app

1. Settings → Integrations (or `/integrations`).
2. Connect **Notion** and paste the integration secret.
3. Optionally **Configure databases** to limit indexing/search scope.

Credentials are stored encrypted per user. Do not put production secrets only in env files.

## Import by URL

Paste a `notion.so` / `notion.site` page URL in the document workflow. The server parses the page ID and fetches blocks via the Notion API using your saved credentials.

**Dev-only env fallback** (off by default):

```bash
ALLOW_NOTION_ENV_CREDENTIAL_FALLBACK=true
NOTION_API_KEY=secret_...
```

Use only for local development when no per-user Notion connection exists.

## Save analysis to Notion

From Analysis Results → **Save to Notion**:

1. Select a database shared with the integration (required unless you supply a parent page ID).
2. Set page title and optional sections / notes.
3. Optionally set a **parent page ID** to create the page under that page instead of as a database row.

API:

- `GET /api/notion/notion-databases`
- `POST /api/notion/save-to-notion`

## Indexing

On startup (unless `SKIP_STARTUP_INDEXING`), connected Notion integrations are indexed up to `INTEGRATION_INDEX_DOC_LIMIT` pages into per-user Pinecone namespaces.

When **selected databases** are configured (Settings → Configure databases → Save & reindex):

- Pages are crawled with Notion `POST /v1/databases/{id}/query`.
- Saving the selection triggers a background reindex.

**Default (no databases selected):** index **all** databases shared with the integration (discovered via search), plus other shared pages. You do not need to pick databases for a full index.

## Search (Integrations UI)

`GET /api/integrations/engineering-documents` and document suggestions call **live** Notion/Confluence APIs first (so search works before Pinecone is warm), then merge optional Pinecone hits.

## Secrets rotation

Rotate the Notion internal-integration secret in Notion, then reconnect in Settings. See [ops/SECRETS_ROTATION.md](./ops/SECRETS_ROTATION.md).

## Related docs

- [KNOWLEDGE_BASE_SETUP.md](./KNOWLEDGE_BASE_SETUP.md) — Confluence + Notion setup overview
- [CONFLUENCE_INTEGRATION_GUIDE.md](./CONFLUENCE_INTEGRATION_GUIDE.md) — Confluence counterpart
