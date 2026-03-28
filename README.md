# Security Design Review Assistant

An AI-assisted **security architecture and design review** platform. It ingests PRDs and design documents, runs **one-shot LLM optimization** (typically one comprehensive model call per analysis instead of several chained calls), and produces structured outputs: components, **STRIDE** (and related) threat modeling, OWASP-oriented findings, summaries, and risk context. The stack includes a **Next.js** web app, a **FastAPI** backend, optional **Pinecone** RAG, and integrations such as **Confluence** and **Jira**.

---

## What it does

| Area | Capabilities |
|------|----------------|
| **Analysis** | Component extraction, threat modeling, security findings, gap-style observations, executive/technical summaries; analysis metadata includes optimization stats (e.g. `llm_calls_required`). |
| **LLMs** | OpenAI, Anthropic, and Google Gemini (see `.env.example` for `DEFAULT_LLM_PROVIDER` / `DEFAULT_LLM_MODEL`). |
| **Knowledge** | Custom knowledge sources, vector search (Pinecone), integration-driven document fetch (Confluence, Notion, SharePoint patterns in app). |
| **Enterprise** | Content moderation hooks, export (e.g. PDF/DOCX flows via API), metrics, user/settings surfaces. |
| **Integrations** | Confluence and Jira API routes under `/api/confluence` and `/api/jira`; optional Redis-oriented background work via env. |

For deeper product and API behavior, see **[docs/](docs/)** (e.g. [QUICK_START.md](docs/QUICK_START.md), [ARCHITECTURE_OVERVIEW.md](docs/ARCHITECTURE_OVERVIEW.md), [API_REFERENCE.md](docs/API_REFERENCE.md)).

---

## Architecture

```
┌─────────────────────┐     ┌─────────────────────┐     ┌──────────────────────┐
│  Frontend (Next.js) │────▶│  Backend (FastAPI)  │────▶│  LLMs (OpenAI / etc.) │
│  localhost:3000     │     │  localhost:8000     │     └──────────────────────┘
└─────────────────────┘     │         │           │
                            │         ▼           │
                            │  ┌──────────────┐   │
                            │  │  MySQL or    │   │
                            │  │  PostgreSQL  │   │
                            │  └──────────────┘   │
                            │         │           │
                            │         ▼           │
                            │  ┌──────────────┐   │
                            │  │ Redis (opt.) │   │
                            │  └──────────────┘   │
                            │         │           │
                            │         ▼           │
                            │  ┌──────────────┐   │
                            │  │ Pinecone     │   │
                            │  │ (optional)   │   │
                            │  └──────────────┘   │
                            └─────────────────────┘
```

**One-shot flow (conceptual):** document in → single structured LLM response → components, threats, findings, summary, and metadata.

---

## Repository layout

```
├── backend/                 # FastAPI application (Python 3.12+)
│   ├── app/
│   │   ├── main.py          # App entry: use uvicorn app.main:app
│   │   ├── routers/       # HTTP routes (mounted under /api/...)
│   │   ├── services/      # Analysis, LLM, indexing, integrations
│   │   ├── models/        # SQLAlchemy / domain models
│   │   └── database/      # DB session and init
│   ├── main.py            # Minimal mock app (Dockerfile default; not full API)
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
- **Node.js** 18+ (frontend)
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
| `DATABASE_URL` | SQLAlchemy URL. Examples in `.env.example`: MySQL via PyMySQL for Cloud SQL; Docker Compose uses Postgres (see `docker-compose.yml`). |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` | LLM providers |
| `DEFAULT_LLM_PROVIDER`, `DEFAULT_LLM_MODEL` | Default model selection |
| `PINECONE_API_KEY`, `PINECONE_ENVIRONMENT` | Vector RAG (optional) |
| `SKIP_STARTUP_INDEXING` | Set to `true` to skip Pinecone/integration indexing on startup (faster local dev without vector infra) |
| `DEBUG` | When `true`, enables OpenAPI UIs: `/docs` and `/redoc` on the backend |
| `NEXT_PUBLIC_API_URL` | Frontend → backend base URL (default `http://localhost:8000`) |
| `SECRET_KEY`, `JWT_SECRET` | Auth/signing (set in real deployments) |
| `REDIS_URL`, `CELERY_BROKER_URL` | Redis for async/celery-style usage |

Full commentary: [.env.example](.env.example).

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
- **Note:** The backend `Dockerfile` runs `uvicorn main:app`, which is the **minimal** `backend/main.py` app, not the full `app.main` API. For the complete product API locally, prefer **Option B** or adjust the Docker `CMD` to `uvicorn app.main:app --host 0.0.0.0 --port 8000`.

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
- **`.env.example`** documents **MySQL** (e.g. Cloud SQL Auth Proxy). Pick one stack and set `DATABASE_URL` consistently.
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

---

## Scripts (root)

| Script | Role |
|--------|------|
| `start.sh` | Creates `.env` from `.env.example` if missing; runs `docker compose up -d` |
| `start-cloud-sql-proxy.sh` | Cloud SQL proxy for MySQL |
| `start-backend.sh` | Legacy helper; starts `main:app` — prefer `uvicorn app.main:app` for full API |
| `start-debug.sh` | Debug-oriented startup (see script) |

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

This repository does not include a `LICENSE` file in the workspace. Use your organization’s default policy or add a license file as appropriate.
