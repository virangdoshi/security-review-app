# Documentation Index

Curated guides for the Security Design Review Assistant. For setup, architecture, and API overview, start with the [root README](../README.md).

## Getting started

| Guide | Topic |
|-------|--------|
| [QUICK_START.md](QUICK_START.md) | Fast setup (Docker or manual) |
| [USAGE_GUIDE.md](USAGE_GUIDE.md) | Feature usage |
| [FAQ.md](FAQ.md) | Common questions |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Issues and fixes |
| [TESTING_GUIDE.md](TESTING_GUIDE.md) | Backend tests |

## Architecture and API

| Guide | Topic |
|-------|--------|
| [ARCHITECTURE_OVERVIEW.md](ARCHITECTURE_OVERVIEW.md) | System design |
| [API_REFERENCE.md](API_REFERENCE.md) | REST API reference |

## Analysis and security

| Guide | Topic |
|-------|--------|
| [SECURITY_ANALYSIS_GUIDE.md](SECURITY_ANALYSIS_GUIDE.md) | How analysis works |
| [THREAT_MODELING_GUIDE.md](THREAT_MODELING_GUIDE.md) | Threat modeling frameworks |
| [GEMINI_CONFIGURATION_GUIDE.md](GEMINI_CONFIGURATION_GUIDE.md) | Gemini provider setup |
| [LOCAL_LLM_GUIDE.md](LOCAL_LLM_GUIDE.md) | Local / Ollama OpenAI-compatible provider |

## Integrations and knowledge

| Guide | Topic |
|-------|--------|
| [KNOWLEDGE_BASE_SETUP.md](KNOWLEDGE_BASE_SETUP.md) | Connect Confluence, Notion |
| [CUSTOM_KNOWLEDGE_GUIDE.md](CUSTOM_KNOWLEDGE_GUIDE.md) | Custom knowledge sources |
| [CONFLUENCE_INTEGRATION_GUIDE.md](CONFLUENCE_INTEGRATION_GUIDE.md) | Confluence export |
| [NOTION_INTEGRATION_GUIDE.md](NOTION_INTEGRATION_GUIDE.md) | Notion connect, URL import, save |
| [JIRA_INTEGRATION_GUIDE.md](JIRA_INTEGRATION_GUIDE.md) | Jira tickets |

## Product features

| Guide | Topic |
|-------|--------|
| [EXPORT_GUIDE.md](EXPORT_GUIDE.md) | PDF/DOCX export |
| [MODERATION_GUIDE.md](MODERATION_GUIDE.md) | Content moderation |
| [API_KEY_GUIDE.md](API_KEY_GUIDE.md) | LLM API keys |

## Operations

| Guide | Topic |
|-------|--------|
| [ops/README.md](ops/README.md) | Ops index |
| [ops/PRODUCTION_DEPLOYMENT.md](ops/PRODUCTION_DEPLOYMENT.md) | Production deploy (Compose on a VM) |
| [ops/ADMIN_BOOTSTRAP.md](ops/ADMIN_BOOTSTRAP.md) | Create first admin / manage users |
| [ops/BACKUP_RESTORE.md](ops/BACKUP_RESTORE.md) | Postgres backup and restore |
| [ops/DEPENDENCY_SECURITY.md](ops/DEPENDENCY_SECURITY.md) | Dependency audits |
| [ops/SECRETS_ROTATION.md](ops/SECRETS_ROTATION.md) | Secrets rotation |
| [SECURITY.md](../SECURITY.md) | Vulnerability reporting |

## Auth and API notes (current)

- Browser: sign in at `/login`; JWT in HttpOnly cookie; UI calls same-origin `/api/*` via `frontend/lib/apiClient.ts`.
- API clients: `POST /api/auth/login/token` → `Authorization: Bearer …`.
- Routes are dual-mounted at `/api/...` and `/api/v1/...`.
- Schema: `alembic upgrade head` (prod entrypoint runs this and fails closed on error).
- Document ownership: `documents.user_id` (legacy null owners are superuser-only until backfilled).

## Sample documents

Example PRDs and TDDs for demos and evals live under [sample-prds-and-design/](sample-prds-and-design/).

## Ops scripts

Useful maintenance scripts are under [backend/scripts/](../backend/scripts/) (`create_admin.py`, `backfill_document_owners.py`, `smoke.sh`, `clear_and_reindex.py`).
