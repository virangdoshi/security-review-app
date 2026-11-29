# Security Design Review Assistant

[![CI](https://github.com/virangdoshi/security-review-app/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/virangdoshi/security-review-app/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An AI-assisted **security design review** platform for engineering teams. Submit a PRD or technical design document to generate component maps, **STRIDE threat models**, prioritized **OWASP-aligned findings**, evidence, and actionable remediation guidance. Follow a review from document submission through findings and an exportable report. The self-hostable stack combines **Next.js** and **FastAPI**, supports hosted and local LLM providers, and can ground reviews in **Confluence** and **Notion** knowledge sources.

<table>
  <tr>
    <td width="33.3%" align="center">
      <a href="docs/assets/demo-design-document-to-review.webm"><img src="docs/assets/demo-design-document-to-review.png" alt="Demo: a design document becomes a security review" /></a><br />
      <strong>1. Design review</strong><br />
      <sub>Document → security posture</sub>
    </td>
    <td width="33.3%" align="center">
      <a href="docs/assets/demo-finding-to-remediation.webm"><img src="docs/assets/demo-finding-to-remediation.png" alt="Demo: a security finding becomes a remediation plan" /></a><br />
      <strong>2. Remediation</strong><br />
      <sub>Finding → engineering plan</sub>
    </td>
    <td width="33.3%" align="center">
      <a href="docs/assets/demo-review-to-report.webm"><img src="docs/assets/demo-review-to-report.png" alt="Demo: an executive-ready security report" /></a><br />
      <strong>3. Reporting</strong><br />
      <sub>Review → shareable decision</sub>
    </td>
  </tr>
</table>

---

## Workflow walkthroughs

Three short walkthroughs cover the complete security-review lifecycle using safe example content:

1. **[Design review](docs/assets/demo-design-document-to-review.webm):** submit a design document and see the completed security-review workspace.
2. **[Remediation](docs/assets/demo-finding-to-remediation.webm):** turn a high-risk authorization finding into evidence-backed, testable engineering actions.
3. **[Reporting](docs/assets/demo-review-to-report.webm):** turn the review into an executive decision brief and export-ready report.

To reproduce the product flow locally, use the [safe local demo](#safe-local-demo) configuration below and the sanitized documents in [`docs/sample-prds-and-design/`](docs/sample-prds-and-design/).

---

## What it does

| Area | Capabilities |
|------|----------------|
| **Analysis** | Component extraction, threat modeling, security findings, gap-style observations, executive/technical summaries; analysis metadata includes optimization stats (e.g. `llm_calls_required`). |
| **LLMs** | OpenAI, Anthropic, and Google Gemini (see `.env.example` for `DEFAULT_LLM_PROVIDER` / `DEFAULT_LLM_MODEL`). |
| **Knowledge** | Custom knowledge sources, vector search (**Pinecone**, configured via server env), and per-user knowledge integrations (**Confluence** and **Notion**) with connect flows and indexing. |
| **Enterprise** | Content moderation hooks, export (PDF/DOCX), metrics, Prometheus `/metrics`, and a **Settings** area for LLM keys, knowledge connections, provider selection, and (superuser) user admin. |
| **Integrations** | **User-scoped** knowledge APIs under `/api/integrations/...` (authenticated). **Jira** and legacy **Confluence** helpers under `/api/jira` and `/api/confluence`. Optional Redis refresh tokens / background helpers via env. |
| **Auth & tenancy** | HttpOnly cookie JWT (browser) + Bearer for API clients; analyses scoped by `user_id`; Alembic migrations; append-only audit log. |

For deeper product and API behavior, see **[docs/](docs/)** (e.g. [QUICK_START.md](docs/QUICK_START.md), [ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md), [API_REFERENCE.md](docs/API_REFERENCE.md)).

**Production deploy:** [docs/ops/PRODUCTION_DEPLOYMENT.md](docs/ops/PRODUCTION_DEPLOYMENT.md). Keep credentials in untracked environment files or a secret manager. Ops index: [docs/ops/README.md](docs/ops/README.md).

## Quick start

Run the app locally with Docker Compose. You’ll need Docker, one LLM API key, and generated values for `SECRET_KEY` and `FERNET_KEY`.

```bash
git clone https://github.com/virangdoshi/security-review-app.git
cd security-review-app
cp .env.example .env
```

Set `SECRET_KEY`, `FERNET_KEY`, and one provider key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, or `GEMINI_API_KEY`) in `.env`. Start the app, then create the first administrator inside the backend container:

```bash
./start.sh
docker compose exec backend python scripts/create_admin.py --email admin@example.com --name "Admin"
```

The script prompts for a password. See [admin bootstrap](docs/ops/ADMIN_BOOTSTRAP.md) for other options.

Open [http://localhost:3000/login](http://localhost:3000/login), upload a design document, and start a review. Stop the stack with `./stop.sh`. For a complete setup guide and troubleshooting, see [docs/QUICK_START.md](docs/QUICK_START.md).

---

## Safe local demo

Use a disposable local database and test API keys only. Do not upload customer documents or add production integration credentials to a demo environment.

1. Copy `.env.example` to `.env`, set a unique `SECRET_KEY` and `FERNET_KEY`, and leave `ALLOW_SELF_REGISTRATION=false`.
2. For an offline UI-only walkthrough, set `SKIP_STARTUP_INDEXING=true` and `ENABLE_LOCAL_DOCUMENT_FALLBACK=true`. This opt-in mode stores uploaded document content in the disposable local SQL database; it is rejected in staging and production.
3. Start the stack with `./start.sh`, then create an admin using `cd backend && python scripts/create_admin.py`.
4. Sign in at [http://localhost:3000/login](http://localhost:3000/login), upload one of the sanitized examples under [`docs/sample-prds-and-design/`](docs/sample-prds-and-design/), and run an analysis. Configure a test LLM provider for live analysis; without one, the upload workflow still works but analysis cannot complete.
5. Walk through the findings, threat model, and export view. Stop the local stack afterwards with `./stop.sh`.

The walkthroughs above are the recommended reproducible demo scripts. Record only with synthetic configuration and the sanitized sample documents. Keep local takes under `artifacts/` (ignored by Git); reviewed, sanitized demo media lives under `docs/assets/`.

---

## Architecture

### System overview

```mermaid
flowchart TB
  subgraph Clients["Presentation"]
    UI["Next.js frontend<br/>Documents · Analysis · Settings · Export"]
  end

  subgraph API["API layer — FastAPI :8000"]
    MW["Auth (cookie/Bearer) · Rate limit · CORS/HSTS"]
    R_DOC["/api[/v1]/documents"]
    R_AN["/api[/v1]/analysis"]
    R_KB["/api[/v1]/knowledge · integrations"]
    R_OUT["/api[/v1]/export · jira · confluence"]
    R_CHAT["/api[/v1]/chat · settings · users · moderation"]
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

More detail: [docs/ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md).

---

## Repository layout

```
├── backend/                 # FastAPI application (Python 3.12+)
│   ├── app/
│   │   ├── main.py          # FastAPI entry: uvicorn app.main:app
│   │   ├── config.py        # Pydantic Settings
│   │   ├── routers/         # HTTP routes (dual-mounted /api and /api/v1)
│   │   ├── services/        # Analysis, LLM, indexing, integrations, audit
│   │   ├── database.py      # SQLAlchemy models + session
│   │   └── ...
│   ├── alembic/             # Schema migrations (alembic upgrade head)
│   ├── Dockerfile
│   ├── docker-entrypoint.sh # Runs Alembic then uvicorn/gunicorn
│   ├── requirements.txt
│   ├── scripts/             # create_admin, reindex helpers, etc.
│   └── tests/               # pytest (CI gates on core auth/tenancy/security)
├── frontend/                # Next.js 15, React 18, Tailwind
│   ├── lib/apiClient.ts     # Same-origin /api + cookie credentials
│   ├── middleware.ts        # Auth gate for app routes
│   └── app/login/           # Sign-in page
├── docs/                    # Guides + docs/ops production runbooks
├── .github/workflows/ci.yml # Backend core pytest + frontend lint/tsc/build
├── docker-compose.yml
├── docker-compose.prod.yml
├── .env.example
└── start.sh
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
| `DATABASE_URL` | SQLAlchemy URL. Defaults to local PostgreSQL in `.env.example`; Docker Compose uses Postgres. |
| `SECRET_KEY` | JWT signing (≥32 chars). Required. |
| `FERNET_KEY` | Credential encryption at rest (Fernet / MultiFernet). Preferred over generating a local key file. |
| `JWT_ISSUER`, `JWT_AUDIENCE` | Verified JWT claims (defaults: `security-review-app`). |
| `ALLOW_SELF_REGISTRATION` | Keep `false` in shared/prod; create users via admin or `scripts/create_admin.py`. |
| `APPLY_LEGACY_SCHEMA_ALTERS` | Dev-only ad-hoc ALTER bridge; **false** in production (use Alembic). |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` | Server LLM defaults (users can also save keys in Settings). |
| `DEFAULT_LLM_PROVIDER`, `DEFAULT_LLM_MODEL` | Default model selection |
| `PINECONE_API_KEY`, `PINECONE_ENVIRONMENT` | Vector RAG (optional for some read paths; required for full ingest/analysis) |
| `SKIP_STARTUP_INDEXING` | `true` skips Pinecone/integration indexing on startup |
| `ENABLE_LOCAL_DOCUMENT_FALLBACK` | Development-only opt-in SQL document storage when Pinecone is unavailable; rejected in staging/production. |
| `ALLOWED_ORIGINS`, `ALLOWED_HOSTS` | CORS and TrustedHost |
| `ENABLE_HSTS` | Send HSTS from the API when you terminate TLS there |
| `ENABLE_REFRESH_TOKENS` | Optional Redis-backed refresh cookies |
| `ENABLE_OTEL` | Optional OpenTelemetry (requires OTEL packages + endpoint) |
| `DEBUG` | When `true`, enables OpenAPI `/docs` and `/redoc` |
| `NEXT_PUBLIC_API_URL` | Browser-facing API origin for docs/scripts; the UI uses same-origin `/api` rewrites |
| `REDIS_URL` | Redis for rate-limit backends / optional refresh tokens |

Full commentary: [.env.example](.env.example).

### Settings and credentials (high level)

- **Settings** (web UI): save **OpenAI**, **Anthropic**, and **Gemini** API keys; connect **Confluence** and **Notion**; choose the active **LLM provider**; superusers manage users (create / activate / deactivate) and see recent audit activity.
- **Authentication**: Sign in at **`/login`**. The browser stores the JWT in an **HttpOnly cookie** (`access_token`) via `POST /api/auth/login`. Feature code calls same-origin **`/api/...`** through [`frontend/lib/apiClient.ts`](frontend/lib/apiClient.ts) (`credentials: 'include'`). Programmatic clients use **`POST /api/auth/login/token`** and `Authorization: Bearer …`.
- **Tenancy**: Analyses are scoped by `analyses.user_id` (owners only, unless explicitly coded otherwise for superusers).
- **Pinecone** remains **server-level** (env vars), not per-user in the UI.
- **Jira** ticket flows use **server-side** integration credentials.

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
# Set DATABASE_URL, SECRET_KEY, FERNET_KEY, keys; DEBUG=true for /docs
# Apply migrations (Compose entrypoint does this automatically):
alembic upgrade head

python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

On startup, the app runs database initialization and (unless `SKIP_STARTUP_INDEXING=true`) indexing work. **Schema changes ship via Alembic** (`backend/alembic/`); do not rely on ad-hoc ALTER in production.

Create the first admin (password from stdin):

```bash
cd backend && python scripts/create_admin.py
```

Open [http://localhost:3000/login](http://localhost:3000/login). Local/dev may bootstrap `admin`/`admin` outside production — change that password before any shared use. See [docs/ops/ADMIN_BOOTSTRAP.md](docs/ops/ADMIN_BOOTSTRAP.md).

**Frontend**

```bash
cd frontend
npm ci
npm run dev
```

The Next.js rewrite proxies **`/api/*`** to the backend. Prefer browsing via **`:3000`** so cookies stay same-origin. `NEXT_PUBLIC_API_URL` is mainly for tooling / docs examples.

### Option C — Frontend scripts

`package.json` includes `dev`, `build`, `start`, `lint`, `type-check`, and debug-oriented scripts. Use `npm run dev` for local UI development against a running backend.

### Production and enterprise deployment

**Full runbook:** [docs/ops/PRODUCTION_DEPLOYMENT.md](docs/ops/PRODUCTION_DEPLOYMENT.md) (Compose on a VM: env, build, verify, admin, TLS, day-2).

- **Backend**: Run **`uvicorn app.main:app`** (not `backend/main.py`). The **`backend/Dockerfile`** uses **`docker-entrypoint.sh`**: runs **`alembic upgrade head`** (fails closed in production-like envs), then single worker by default, or **`UVICORN_WORKERS`** > 1 for **gunicorn** + Uvicorn workers. Image runs as a non-root user; uploads use a volume in **`docker-compose.prod.yml`**.
- **Frontend**: The **`frontend/Dockerfile`** builds **Next.js `standalone`** and runs **`node server.js`** (not `next dev`). Set **`INTERNAL_API_URL`** in Compose so server-side rewrites reach the API by Docker DNS (e.g. `http://backend:8000`); set **`NEXT_PUBLIC_API_URL`** / **`PUBLIC_WEB_URL`** to the browser-facing origin.
- **Compose**: **`docker-compose.yml`** uses **`frontend/Dockerfile.dev`** for hot reload with bind mounts. Use **`docker-compose.prod.yml`** with **`frontend/Dockerfile`** for a **production-style** stack without source mounts:  
  `docker compose -f docker-compose.prod.yml --env-file .env up -d --build`
- **Configuration**: Set **`SECRET_KEY`** (≥32 chars), a valid **`FERNET_KEY`**, **`POSTGRES_PASSWORD`**, **`PUBLIC_WEB_URL`**, **`ALLOWED_ORIGINS`**, **`ALLOWED_HOSTS`**, and **`ALLOW_SELF_REGISTRATION=false`**. Prod Compose forces **`ENVIRONMENT=production`** / **`DEBUG=false`** / Postgres (sqlite rejected). Optional **`ENABLE_HSTS=true`** when the API is served over HTTPS. See **`.env.example`** and [docs/ops/PRODUCTION_DEPLOYMENT.md](docs/ops/PRODUCTION_DEPLOYMENT.md).
- **Health / metrics**: **`GET /health/live`**, **`GET /health/ready`** (DB required; Redis/vector reported), Prometheus text at **`GET /metrics`**. Rate limiting via **SlowAPI** (`app/rate_limit.py`).
- **Ops**: Backup/restore [docs/ops/BACKUP_RESTORE.md](docs/ops/BACKUP_RESTORE.md) and the [ops index](docs/ops/README.md).

---

## API overview

REST handlers are dual-mounted under **`/api/...`** and **`/api/v1/...`** (same handlers). Prefer `/api/v1` for new clients; the UI uses `/api`.

| Prefix | Area |
|--------|------|
| `/api/auth` | Login (cookie), login/token (Bearer), refresh (optional), logout, `/me` |
| `/api/analysis` | Analysis CRUD, search, statuses (tenant-scoped) |
| `/api/chat` | Chat |
| `/api/documents` | Documents |
| `/api/knowledge` | Knowledge base |
| `/api/integrations` | Third-party document fetch / integration helpers |
| `/api/confluence`, `/api/jira` | Atlassian |
| `/api/settings`, `/api/users` | Settings; admin user + audit list |
| `/api/moderation` | Moderation |
| `/api/export` | Export |
| `/api/metrics` | App metrics |
| `/metrics` | Prometheus scrape (not under `/api`) |

**Health**

```bash
curl -s http://localhost:8000/health/live
curl -s http://localhost:8000/health/ready
```

**Example — login (cookie for browsers)**

```bash
curl -c cookies.txt -X POST "http://localhost:8000/api/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "YOUR_PASSWORD"}'
```

**Example — login (Bearer for scripts)**

```bash
TOKEN=$(curl -s -X POST "http://localhost:8000/api/auth/login/token" \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "YOUR_PASSWORD"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
```

**Example — start analysis**

```bash
curl -X POST "http://localhost:8000/api/analysis/analyze" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"document_id": "YOUR_DOC_ID", "analysis_type": "security", "options": {"sync": true}}'
```

**Example — fetch result**

```bash
curl -H "Authorization: Bearer $TOKEN" \
  "http://localhost:8000/api/analysis/analyze/ANALYSIS_ID"
```

Interactive docs: enable `DEBUG=true`, then open [http://localhost:8000/docs](http://localhost:8000/docs).

---

## Database notes

- **Docker Compose** uses PostgreSQL (`DATABASE_URL=postgresql://...`).
- **Migrations**: from `backend/`, run `alembic upgrade head` (also run by `docker-entrypoint.sh`). Current head includes baseline schema columns and `audit_logs`.
- **`.env.example`** defaults to **local PostgreSQL**. MySQL/Cloud SQL is still possible by overriding `DATABASE_URL`.
- **Backups**: [docs/ops/BACKUP_RESTORE.md](docs/ops/BACKUP_RESTORE.md).

---

## Testing and quality (backend)

From `backend/` with venv activated:

```bash
# CI core gate (auth, tenancy, security, rate-limit /api/v1)
PYTHONPATH=. pytest \
  tests/unit/test_auth_real.py \
  tests/unit/test_analysis_tenancy.py \
  tests/unit/test_security.py \
  tests/unit/test_auth_fix_verification.py \
  tests/unit/test_auth_rate_limit.py \
  -q

# Broader unit suite
pytest
```

Tooling: **pytest**, **ruff** (selected paths in CI), **black**, **isort**, **mypy**, **bandit**. See [backend/tests/README.md](backend/tests/README.md).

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
| `start.sh` | Creates `.env` from `.env.example` if missing; `docker compose up -d` |
| `stop.sh` | `docker compose down` |
| `start-backend.sh` | Local venv backend: Postgres via Compose, Alembic, uvicorn `app.main:app` |
| `start-debug.sh` | Local debug: Compose DB + backend + Next.js (login at `:3000/login`) |
| `stop-debug.sh` | Stop local uvicorn / Next debug processes |
| `start-cloud-sql-proxy.sh` | Optional Cloud SQL Auth Proxy (`CLOUD_SQL_INSTANCE` required) |

Maintenance scripts (`clear_and_reindex`, `backfill_document_owners`, `smoke.sh`) live under [`backend/scripts/`](backend/scripts/). Admin bootstrap: [`backend/scripts/create_admin.py`](backend/scripts/create_admin.py). Security reports: [`SECURITY.md`](SECURITY.md).

---

## Documentation index

| Document | Topic |
|----------|--------|
| [docs/QUICK_START.md](docs/QUICK_START.md) | Fast setup |
| [docs/USAGE_GUIDE.md](docs/USAGE_GUIDE.md) | Feature usage |
| [docs/API_REFERENCE.md](docs/API_REFERENCE.md) | API (paths under `/api` and `/api/v1`) |
| [docs/ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md) | System design |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common issues |
| [docs/ops/PRODUCTION_DEPLOYMENT.md](docs/ops/PRODUCTION_DEPLOYMENT.md) | Production deploy (Compose on a VM) |
| [docs/ops/ADMIN_BOOTSTRAP.md](docs/ops/ADMIN_BOOTSTRAP.md) | First admin user |
| [docs/ops/BACKUP_RESTORE.md](docs/ops/BACKUP_RESTORE.md) | Postgres backup/restore |
| [docs/ops/DEPENDENCY_SECURITY.md](docs/ops/DEPENDENCY_SECURITY.md) | Dependency audits |
| [docs/ops/README.md](docs/ops/README.md) | Ops index |

Additional guides live under [docs/](docs/) (index: [docs/README.md](docs/README.md)).

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development checks, pull-request expectations, and guidance on handling sensitive material. Community expectations are in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

---

## Support

- Start with [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) and [docs/FAQ.md](docs/FAQ.md).
- Use the backend `/health` endpoint and logs (`backend.log` when file logging is active) for operations debugging.

---

## License

This project is licensed under the [MIT License](LICENSE).
