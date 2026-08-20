# Security Design Review Assistant

An AI-assisted **security architecture and design review** platform. It ingests PRDs and design documents, runs **one-shot LLM optimization** (typically one comprehensive model call per analysis instead of several chained calls), and produces structured outputs: components, **STRIDE** (and related) threat modeling, OWASP-oriented findings, summaries, and risk context. The stack includes a **Next.js** web app, a **FastAPI** backend, optional **Pinecone** RAG, and integrations such as **Confluence** and **Jira**.

---

## What it does

| Area | Capabilities |
|------|----------------|
| **Analysis** | Component extraction, threat modeling, security findings, gap-style observations, executive/technical summaries; analysis metadata includes optimization stats (e.g. `llm_calls_required`). |
| **LLMs** | OpenAI, Anthropic, and Google Gemini (see `.env.example` for `DEFAULT_LLM_PROVIDER` / `DEFAULT_LLM_MODEL`). |
| **Knowledge** | Custom knowledge sources, vector search (**Pinecone**, configured via server env), and per-user knowledge integrations (**Confluence** and **Notion**) with connect flows and indexing. |
| **Enterprise** | Content moderation hooks, export (e.g. PDF/DOCX flows via API), metrics, and a **Settings** area for LLM keys, knowledge connections, and provider selection. |
| **Integrations** | **User-scoped** knowledge APIs under `/api/integrations/...` (authenticated). **Jira** and legacy **Confluence** helpers under `/api/jira` and `/api/confluence` (often server-stored credentials). Optional Redis-oriented background work via env. |

For deeper product and API behavior, see **[docs/](docs/)** (e.g. [QUICK_START.md](docs/QUICK_START.md), [ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md), [API_REFERENCE.md](docs/API_REFERENCE.md)).

---

## Architecture

### System overview

```mermaid
flowchart TB
  subgraph Clients["Presentation"]
    UI["Next.js frontend<br/>Documents · Analysis · Settings · Export"]
  end

  subgraph API["API layer — FastAPI :8000"]
    MW["Auth · Rate limit · Security headers"]
    R_DOC["/api/documents"]
    R_AN["/api/analysis"]
    R_KB["/api/knowledge · /api/integrations"]
    R_OUT["/api/export · /api/jira · /api/confluence"]
    R_CHAT["/api/chat · /api/settings · /api/moderation"]
  end

  subgraph Services["Service layer"]
    DocSvc["DocumentService"]
    AnSvc["AnalysisService"]
    Hybrid["HybridSecurityAnalyzer"]
    Review["Review pipeline<br/>severity · dedup · evidence"]
    VecSvc["VectorService"]
    IntMgr["IntegrationsManager"]
    LLM["LLMService"]
    Mod["Moderation · PII"]
  end

  subgraph Data["Data stores"]
    SQL[("PostgreSQL / MySQL<br/>analyses · users · credentials")]
    PC[("Pinecone<br/>documents · integrations · analyses")]
    FS["Upload files"]
    Redis[("Redis — optional")]
  end

  subgraph External["External systems"]
    LLMs["OpenAI · Anthropic · Gemini"]
    Sources["Confluence · Notion"]
    Jira["Jira"]
  end

  UI --> MW
  MW --> R_DOC & R_AN & R_KB & R_OUT & R_CHAT
  R_DOC --> DocSvc
  R_AN --> AnSvc
  R_KB --> IntMgr & VecSvc
  R_OUT --> AnSvc
  R_CHAT --> LLM

  DocSvc --> VecSvc & FS & AnSvc
  AnSvc --> Hybrid --> Review
  AnSvc --> DocSvc & VecSvc & IntMgr & LLM & Mod
  Hybrid --> LLM
  LLM --> Mod --> LLMs
  VecSvc --> PC & LLMs
  IntMgr --> Sources & VecSvc
  AnSvc --> SQL & PC
  DocSvc --> SQL
  IntMgr --> SQL
```

### End-to-end analysis data flow

Default runtime path uses **hybrid chunked analysis** (`ANALYSIS_APPROACH=hybrid`): component extraction, optional KB grounding, per-chunk LLM analysis, then a deterministic review pipeline.

```mermaid
sequenceDiagram
  autonumber
  actor User
  participant UI as Next.js UI
  participant API as FastAPI
  participant Doc as DocumentService
  participant Vec as VectorService / Pinecone
  participant An as AnalysisService
  participant Hybrid as HybridAnalyzer
  participant KB as IntegrationsManager
  participant LLM as LLMService
  participant Rev as Review pipeline
  participant DB as SQL DB

  User->>UI: Upload PRD / design doc<br/>or fetch from Confluence/Notion
  UI->>API: POST /api/documents/upload<br/>(or integrations fetch-by-url)
  API->>Doc: Extract text (PDF / Markdown)
  Doc->>Vec: Chunk → embed → upsert namespace "documents"
  Doc->>DB: Store document metadata
  Doc-->>API: document_id (+ optional auto_analysis_id)
  API-->>UI: Navigate to /analysis?documentId=…

  UI->>API: POST /api/analysis/analyze
  API->>An: Create pending analysis (BackgroundTasks)
  An->>DB: Persist status=pending
  API-->>UI: analysis_id

  loop Poll until complete
    UI->>API: GET /api/analysis/analyze/{id}/status
  end

  An->>Doc: Load content from Pinecone
  An->>LLM: Extract components
  opt SECURITY_REVIEW_GROUND_WITH_KB
    An->>KB: search_all (top KB chunks)
    KB->>Vec: Vector search integrations namespaces
  end
  An->>Hybrid: Analyze document chunks
  loop Each chunk
    Hybrid->>LLM: analyze_security(chunk + components + KB context)
    LLM-->>Hybrid: findings / threats / components
  end
  Hybrid->>Rev: Merge → severity → dedup → evidence verify
  Rev-->>An: Structured AnalysisResponse
  An->>DB: Save components, threats, findings, summary
  An->>Vec: Optional upsert to "analyses" namespace
  UI->>API: GET /api/analysis/analyze/{id}
  API-->>UI: Full results (components · STRIDE threats · findings · summary)

  opt Downstream actions
    UI->>API: Export PDF/DOCX · create Jira tickets · save Confluence page
  end
```

### Knowledge indexing & RAG path

```mermaid
flowchart LR
  subgraph Connect["Connect"]
    Creds["User credentials<br/>Settings UI"]
    Conn["POST /api/integrations/{name}/connect"]
  end

  subgraph Index["Index — startup or on demand"]
    Idx["IndexingService"]
    Fetch["Fetch pages from<br/>Confluence / Notion"]
    Classify["Classify · score security relevance"]
    Chunk["Chunk + embed via LLMService"]
    Upsert["Upsert Pinecone<br/>integrations_* namespaces"]
    Meta["SQL catalog for UI listing"]
  end

  subgraph Use["Use at analysis time"]
    Search["IntegrationsManager.search_all"]
    Ground["Minimal KB context<br/>injected into hybrid prompts"]
  end

  Creds --> Conn --> Idx
  Idx --> Fetch --> Classify --> Chunk --> Upsert
  Classify --> Meta
  Upsert --> Search --> Ground
```

### Flow summary

| Stage | What happens |
|-------|----------------|
| **Ingest** | Upload or integration fetch → text extraction → chunk/embed → Pinecone `documents` (+ SQL metadata). |
| **Analyze** | Pending analysis row → load content → LLM component extract → optional KB RAG → hybrid per-chunk LLM analysis → review pipeline. |
| **Persist** | SQL `analyses` (components, threats, findings, summary, metadata); optional Pinecone `analyses` mirror. |
| **Act** | UI polls results; export PDF/DOCX; open Jira tickets; publish to Confluence. |
| **Knowledge** | Connect integrations → index into Pinecone → retrieve top chunks to ground analysis prompts. |

LLM calls go through **LLMService** with **moderation/PII** hooks. Providers (OpenAI, Anthropic, Gemini) are selected from server defaults or per-user **Settings** keys. Alternative approaches (`optimized`, `comprehensive`, one-shot) remain available via env; hybrid is the default.

More detail: [docs/ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md), [docs/DATA_FLOW_DIAGRAM.md](docs/DATA_FLOW_DIAGRAM.md), [docs/ONE_SHOT_OPTIMIZATION_GUIDE.md](docs/ONE_SHOT_OPTIMIZATION_GUIDE.md).

---

## Repository layout

```
├── backend/                 # FastAPI application (Python 3.12+)
│   ├── app/
│   │   ├── main.py          # Full FastAPI app entry: uvicorn app.main:app
│   │   ├── routers/       # HTTP routes (mounted under /api/...)
│   │   ├── services/      # Analysis, LLM, indexing, integrations
│   │   ├── models/        # SQLAlchemy / domain models
│   │   └── database/      # DB session and init
│   ├── Dockerfile         # Backend container entrypoint (app.main)
│   ├── requirements.txt
│   ├── init_db.py         # Optional DB setup script (see script docstring)
│   └── tests/             # pytest suite (unit / integration / e2e)
├── frontend/              # Next.js 14, React 18, Tailwind
│   └── package.json
├── docs/                  # Guides, API notes, troubleshooting
├── docker-compose.yml     # Postgres + Redis + backend + frontend
├── .env.example           # Copy to .env at repo root
├── start.sh               # Docker Compose helper
└── start-cloud-sql-proxy.sh   # For Google Cloud SQL (MySQL) local proxy
```

---

## Prerequisites

- **Python** 3.12+ (backend `requirements.txt` / tooling in `pyproject.toml`)
- **Node.js** 20.10+ (frontend; enforced by `frontend/package.json`)
- **Database**: either
  - **PostgreSQL** (used by `docker-compose.yml`), or
  - **MySQL** (e.g. Cloud SQL via Auth Proxy on `127.0.0.1:3306` as described in `.env.example`)
- **API keys** as needed: at minimum configure LLM keys in `.env`; Pinecone and integrations are optional for many flows
- **Redis** optional locally; Docker Compose provides Redis for parity with `REDIS_URL`-driven features

---

## Configuration

### Environment files

1. Copy the template and edit values:

   ```bash
   cp .env.example .env
   ```

2. For local backend-only work you can also place variables in `backend/.env` (the app loads both root and backend env files).

### Important variables (non-exhaustive)

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | SQLAlchemy URL. `.env.example` now defaults to local PostgreSQL (`postgresql://...@127.0.0.1:5432/...`); Docker Compose also uses Postgres (see `docker-compose.yml`). |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` | LLM providers (server defaults; users can also save keys in **Settings**, which take precedence when configured) |
| `ALLOW_CONFLUENCE_ENV_CREDENTIAL_FALLBACK` | Optional: allow Confluence env/legacy credentials when user credentials are absent (see `.env.example`) |
| `DEFAULT_LLM_PROVIDER`, `DEFAULT_LLM_MODEL` | Default model selection |
| `PINECONE_API_KEY`, `PINECONE_ENVIRONMENT` | Vector RAG (optional) |
| `SKIP_STARTUP_INDEXING` | Set to `true` to skip Pinecone/integration indexing on startup (faster local dev without vector infra) |
| `DEBUG` | When `true`, enables OpenAPI UIs: `/docs` and `/redoc` on the backend |
| `NEXT_PUBLIC_API_URL` | Frontend → backend base URL (default `http://localhost:8000`) |
| `SECRET_KEY`, `JWT_SECRET` | Auth/signing (set in real deployments) |
| `REDIS_URL`, `CELERY_BROKER_URL` | Redis for async/celery-style usage |

Full commentary: [.env.example](.env.example).

### Settings and credentials (high level)

- **Settings** (web UI): save **OpenAI**, **Anthropic**, and **Gemini** API keys; connect **Confluence** and **Notion** for your account; choose the active **LLM provider** when keys allow it.
- **Authentication**: integration and user key APIs expect a **JWT** (e.g. after `POST /api/auth/login`); the frontend sends `Authorization: Bearer …` using a token stored as `auth_token` (or `access_token`) in `localStorage`.
- **Pinecone** remains **server-level** (env vars), not per-user in the UI.
- **Jira** ticket flows use **server-side** integration credentials (e.g. `jira-main` or a fallback from Confluence-style credentials), not the same per-user connect model as the three knowledge sources above.

Canonical UI lists for integration types live in [`frontend/lib/integrationsCatalog.ts`](frontend/lib/integrationsCatalog.ts); backend knowledge slugs are defined in `backend/app/integration_scope.py`.

---

## Run the application

### Option A — Docker Compose (full stack)

From the repository root (after creating `.env` from `.env.example` and filling keys):

```bash
./start.sh
# or: docker compose up -d
```

- Frontend: [http://localhost:3000](http://localhost:3000)
- Backend: [http://localhost:8000](http://localhost:8000)
- API docs (when `DEBUG=true`): [http://localhost:8000/docs](http://localhost:8000/docs)

Compose wires **PostgreSQL** and **Redis**; set `DATABASE_URL` accordingly if you override services.

### Option B — Manual (recommended for full backend)

**Backend**

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env     # or rely on ../.env
# Set DATABASE_URL, keys, DEBUG=true for /docs

python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

On startup, the app runs database initialization and (unless `SKIP_STARTUP_INDEXING=true`) indexing work. Optional: run `python init_db.py` if your workflow requires a standalone schema step (see script usage in-repo).

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL` (e.g. in shell or `.env.local`) to match the backend origin.

### Option C — Frontend scripts

`package.json` includes `dev`, `build`, `start`, `lint`, `type-check`, and debug-oriented scripts. Use `npm run dev` for local UI development against a running backend.

### Production and enterprise deployment

- **Backend**: Run **`uvicorn app.main:app`** (not `backend/main.py`). The **`backend/Dockerfile`** uses **`docker-entrypoint.sh`**: single worker by default, or set **`UVICORN_WORKERS`** > 1 to run **gunicorn** with Uvicorn workers. Image runs as a non-root user; uploads use a volume in **`docker-compose.prod.yml`**.
- **Frontend**: The **`frontend/Dockerfile`** builds **Next.js `standalone`** and runs **`node server.js`** (not `next dev`). Set **`INTERNAL_API_URL`** in Compose so server-side rewrites reach the API by Docker DNS (e.g. `http://backend:8000`); set **`NEXT_PUBLIC_API_URL`** / **`PUBLIC_WEB_URL`** to the browser-facing origin.
- **Compose**: **`docker-compose.yml`** uses **`frontend/Dockerfile.dev`** for hot reload with bind mounts. Use **`docker-compose.prod.yml`** with **`frontend/Dockerfile`** for a **production-style** stack without source mounts:  
  `docker compose -f docker-compose.prod.yml --env-file .env up -d --build`
- **Configuration**: Set **`ENVIRONMENT=production`** (or **`staging`**), **`DEBUG=false`**, a **`SECRET_KEY`** of at least 32 characters, **`ALLOWED_HOSTS`**, and **`ALLOWED_ORIGINS`**. Optional **`ENABLE_HSTS=true`** when the API is served over HTTPS. See **`.env.example`**.
- **Health checks**: **`GET /health/live`** (liveness, no database), **`GET /health`** and **`GET /health/ready`** (readiness, includes DB). Rate limiting is enforced via **SlowAPI** middleware and the shared limiter in **`app/rate_limit.py`**.

---

## API overview

All documented REST handlers live under the **`/api`** prefix (unless noted).

| Prefix | Area |
|--------|------|
| `/api/auth` | Authentication |
| `/api/analysis` | Analysis CRUD, search, statuses |
| `/api/chat` | Chat |
| `/api/documents` | Documents |
| `/api/knowledge` | Knowledge base |
| `/api/integrations` | Third-party document fetch / integration helpers |
| `/api/confluence`, `/api/jira` | Atlassian |
| `/api/settings`, `/api/users` | Settings and users |
| `/api/moderation` | Moderation |
| `/api/export` | Export |
| `/api/metrics` | Metrics |

**Health**

```bash
# Liveness
curl -s http://localhost:8000/health/live

# Readiness (database-aware)
curl -s http://localhost:8000/health
```

**Example — start analysis** (paths are under `/api/analysis`):

```bash
curl -X POST "http://localhost:8000/api/analysis/analyze" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "YOUR_DOC_ID", "analysis_type": "security", "options": {"sync": true}}'
```

**Example — fetch result**

```bash
curl "http://localhost:8000/api/analysis/analyze/ANALYSIS_ID"
```

**Example — export**

```bash
curl -X POST "http://localhost:8000/api/export/export" \
  -H "Content-Type: application/json" \
  -d '{"analysis_id": "ANALYSIS_ID", "format": "pdf", "audience": "technical"}'
```

Interactive docs: enable `DEBUG=true`, then open [http://localhost:8000/docs](http://localhost:8000/docs).

> **Note:** Some older docs may show `/analyze` without the `/api/analysis` prefix. The mounted routes are under **`/api/analysis/...`**.

---

## Database notes

- **Docker Compose** uses PostgreSQL (`DATABASE_URL=postgresql://...` in `docker-compose.yml`).
- **`.env.example`** defaults to **local PostgreSQL**. If needed, you can still use MySQL/Cloud SQL by overriding `DATABASE_URL`.
- **Postgres → MySQL migration** (if you maintain legacy Postgres data): see the `copy_postgres_to_cloud_sql.py` script and comments in the existing README section of `.env.example`; run with care and backups.

---

## Testing and quality (backend)

From `backend/` with venv activated:

```bash
# Full suite (see pyproject.toml for coverage thresholds)
pytest

# Subset examples
pytest tests/unit -v
pytest tests/integration -v
```

Tooling configured in `pyproject.toml`: **pytest** (coverage gate), **black**, **isort**, **mypy**, **bandit**. See [backend/tests/README.md](backend/tests/README.md) for layout and conventions.

### Dependency security

Pinned application dependencies live in `backend/requirements.txt` / `backend/requirements-test.txt` and `frontend/package.json` (with npm `overrides` for transitive fixes). Prefer Dependabot PRs and local audits when upgrading:

```bash
# Frontend
cd frontend && npm audit

# Backend (from a venv with pip-audit installed)
cd backend && pip-audit -r requirements.txt
```

PDF uploads use **`pypdf`** (not the unmaintained `PyPDF2` package).

---

## Scripts (root)

| Script | Role |
|--------|------|
| `start.sh` | Creates `.env` from `.env.example` if missing; runs `docker compose up -d` |
| `start-cloud-sql-proxy.sh` | Cloud SQL proxy for MySQL |
| `start-backend.sh` | Backend helper that boots `uvicorn app.main:app` and provisions `backend/.env` if missing |
| `start-debug.sh` | Debug-oriented startup for frontend + backend + checks (Cloud SQL proxy aware) |

Maintenance scripts (`compare_reviews`, `clear_and_reindex`, verbose logging, raw output capture) live under [`backend/scripts/`](backend/scripts/).

---

## Documentation index

| Document | Topic |
|----------|--------|
| [docs/QUICK_START.md](docs/QUICK_START.md) | Fast setup |
| [docs/USAGE_GUIDE.md](docs/USAGE_GUIDE.md) | Feature usage |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | API (verify paths against `/api/...` in app) |
| [docs/ONE_SHOT_OPTIMIZATION_GUIDE.md](docs/ONE_SHOT_OPTIMIZATION_GUIDE.md) | One-shot analysis |
| [docs/TESTING_GUIDE.md](docs/TESTING_GUIDE.md) | Testing |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common issues |
| [docs/KNOWLEDGE_BASE_SETUP.md](docs/KNOWLEDGE_BASE_SETUP.md) | Integrations |
| [docs/ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md) | System design |
| [docs/ops/DEPENDENCY_SECURITY.md](docs/ops/DEPENDENCY_SECURITY.md) | Dependency audits and pins |
| [docs/ops/SECRETS_ROTATION.md](docs/ops/SECRETS_ROTATION.md) | Secrets / key rotation |

Additional guides (Confluence, Jira, Gemini, moderation, metrics, etc.) live under [docs/](docs/).

---

## Contributing

1. Branch from the default branch and keep changes focused.
2. Add or update tests for behavior changes; run `pytest` in `backend/`.
3. Match existing formatting (Black/isort) and typing discipline where the project enforces it.
4. Update user-facing docs when behavior or configuration changes.

---

## Support

- Start with [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) and [docs/FAQ.md](docs/FAQ.md).
- Use the backend `/health` endpoint and logs (`backend.log` when file logging is active) for operations debugging.

---

## License

This project is licensed under the [MIT License](LICENSE).
