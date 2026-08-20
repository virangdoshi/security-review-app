# Quick Start Guide

## Get started in minutes

### Option 1: Docker Compose (recommended)

```bash
git clone https://github.com/virangdoshi/security-review-app.git
cd security-review-app

cp .env.example .env
# Required: SECRET_KEY (≥32 chars), FERNET_KEY, at least one LLM key
# Recommended: ALLOW_SELF_REGISTRATION=false, JWT_ISSUER / JWT_AUDIENCE

./start.sh
# or: docker compose up -d
```

Compose runs Postgres + Redis + API + frontend. The backend entrypoint applies **`alembic upgrade head`**.

**Access:** http://localhost:3000/login

**Stop Compose:** `./stop.sh`

---

### Option 2: Manual development setup

```bash
# Postgres (example)
docker compose up -d db

# Backend (Terminal 1)
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # set DATABASE_URL, SECRET_KEY, FERNET_KEY, LLM keys
alembic upgrade head
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Frontend (Terminal 2)
cd frontend
npm install
npm run dev
```

**Access:**
- App (use this origin for cookies): http://localhost:3000
- Login: http://localhost:3000/login
- Backend: http://localhost:8000
- API docs (`DEBUG=true`): http://localhost:8000/docs

### First admin

```bash
cd backend
python scripts/create_admin.py   # password from stdin
```

Local/dev may auto-bootstrap `admin`/`admin` outside production — change that password before shared use. See [ops/ADMIN_BOOTSTRAP.md](ops/ADMIN_BOOTSTRAP.md).

## First steps

### 1. Sign in

Open `/login`, then use the dashboard. Browser API calls use an HttpOnly cookie (not `localStorage`).

### 2. Upload a document

1. Open Documents / Upload
2. Drag & drop a PDF or Markdown file
3. Start security analysis

Sample docs: [sample-prds-and-design/](sample-prds-and-design/).

### 3. Explore analysis results

After analysis completes you will see components, STRIDE-oriented threats, prioritized findings, and summaries. Results are **tenant-scoped** to your user.

### 4. Chat with your analysis

Use Chat to ask about findings, priorities, and remediation.

### 5. Connect knowledge (optional)

Settings → Integrations: Confluence / Notion. Pinecone remains a server env secret.

## Essential configuration

```env
DATABASE_URL=postgresql://postgres:password@127.0.0.1:5432/security_review
SECRET_KEY=generate-a-long-random-string-at-least-32-chars
FERNET_KEY=   # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
JWT_ISSUER=security-review-app
JWT_AUDIENCE=security-review-app
ALLOW_SELF_REGISTRATION=false
OPENAI_API_KEY=...   # or GEMINI_API_KEY / ANTHROPIC_API_KEY
SKIP_STARTUP_INDEXING=true   # local without Pinecone
```

Minimum for a smoke test: `SECRET_KEY`, `FERNET_KEY`, Postgres, one LLM key. Full analysis ingest wants Pinecone.

## Common use cases

- **PRD review** — upload PRD → review findings → chat → export
- **Architecture assessment** — upload design docs → analyze → ground with KB
- **API review** — upload specs → auth/findings focus → recommendations

## Documentation

- [USAGE_GUIDE.md](USAGE_GUIDE.md) — features
- [KNOWLEDGE_BASE_SETUP.md](KNOWLEDGE_BASE_SETUP.md) — integrations
- [ops/PRODUCTION_READINESS_PLAN.md](ops/PRODUCTION_READINESS_PLAN.md) — prod checklist
- [ops/HARDENING_PASS_SUMMARY.md](ops/HARDENING_PASS_SUMMARY.md) — breaking auth/API changes
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) · [FAQ.md](FAQ.md) · [README.md](README.md)

## Need help?

| Symptom | Fix |
|---------|-----|
| Login / 401 | Use http://localhost:3000 (not :8000) so `/api` cookies are same-origin |
| Schema errors | `cd backend && alembic upgrade head` |
| Upload rejected | Check size/extension; `MAX_FILE_SIZE` in env |
| Analysis needs vectors | Configure Pinecone; SQL get/list still works without it |

Production: [ops/PRODUCTION_READINESS_PLAN.md](ops/PRODUCTION_READINESS_PLAN.md), [ops/BACKUP_RESTORE.md](ops/BACKUP_RESTORE.md), [ops/SLO.md](ops/SLO.md).
