# Production deployment (Docker Compose on a VM)

Step-by-step guide for a production-style deploy on a single host using
[`docker-compose.prod.yml`](../../docker-compose.prod.yml).

This is the supported on-prem path. Kubernetes / Helm charts are not shipped;
map the same four services (`frontend`, `backend`, `db`, `redis`) yourself if
you need an orchestrator.

Related runbooks:

- [ADMIN_BOOTSTRAP.md](ADMIN_BOOTSTRAP.md) — first admin user
- [BACKUP_RESTORE.md](BACKUP_RESTORE.md) — Postgres dump / restore
- [SECRETS_ROTATION.md](SECRETS_ROTATION.md) — rotate `SECRET_KEY` / `FERNET_KEY`
- [SLO.md](SLO.md) — health targets and on-call notes
- [PRODUCTION_READINESS_PLAN.md](PRODUCTION_READINESS_PLAN.md) — hardening checklist

---

## 1. Prerequisites

| Requirement | Notes |
|-------------|--------|
| Linux VM (or similar) | Disk for Postgres volume + uploads |
| Docker Engine + Compose v2 | `docker compose version` |
| Open ports | `3000` (UI), `8000` (API) on localhost or behind a reverse proxy |
| LLM API key | At least one of OpenAI / Anthropic / Gemini (env or Settings UI after login) |
| Optional | Pinecone keys for full vector RAG / startup indexing |

Do **not** use [`docker-compose.yml`](../../docker-compose.yml) for shared
production: that file uses bind mounts and the frontend **dev** image.

---

## 2. Environment preparation

From the repository root:

```bash
cp .env.example .env
chmod 600 .env
```

Edit `.env`. Values below are what **`docker-compose.prod.yml`** and
`validate_production_settings()` expect.

### Required

| Variable | Purpose |
|----------|---------|
| `POSTGRES_PASSWORD` | Password for the Compose `db` service (also embedded in backend `DATABASE_URL`) |
| `SECRET_KEY` | JWT signing; **≥ 32 characters** |
| `FERNET_KEY` | Valid Fernet key; encrypts integration / user API credentials at rest |
| `ALLOWED_ORIGINS` | Browser origins for CORS (must include the UI URL; **no `*`**) |
| `PUBLIC_WEB_URL` | Browser-facing UI origin (e.g. `https://sdr.example.com`). Build arg for Next.js |

Generate secrets (run on a trusted machine; paste into `.env`):

```bash
# SECRET_KEY (≥32 chars)
openssl rand -hex 32

# FERNET_KEY (must be a valid Fernet key — random strings will fail startup)
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### Strongly recommended

| Variable | Purpose |
|----------|---------|
| `ALLOWED_HOSTS` | TrustedHost list (API hostname(s), plus `backend` for in-Compose DNS) |
| `ALLOW_SELF_REGISTRATION=false` | Keep false on shared hosts |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | Server-side LLM defaults |
| `PINECONE_API_KEY`, `PINECONE_ENVIRONMENT` | Required for full ingest / analysis RAG |
| `UVICORN_WORKERS` | Backend workers (Compose prod default: `2`) |
| `GUNICORN_TIMEOUT` | Worker timeout seconds (default `120`; raise for long local-LLM analyses) |

### Set by Compose (do not override casually)

`docker-compose.prod.yml` forces:

- `ENVIRONMENT=production`
- `DEBUG=false`
- `APPLY_LEGACY_SCHEMA_ALTERS=false` (Alembic only — no ad-hoc `ALTER TABLE`)
- `DATABASE_URL=postgresql://postgres:${POSTGRES_PASSWORD}@db:5432/security_review`
- `REDIS_URL=redis://redis:6379/0`
- Frontend build `INTERNAL_API_URL=http://backend:8000` (server-side `/api` rewrite)

Optional:

- `SKIP_STARTUP_INDEXING=true` if Pinecone is not configured yet (API still starts; RAG limited)
- `ENABLE_REFRESH_TOKENS=true` only if Redis is healthy (Compose ships Redis; startup **fails** if refresh is on and Redis is unreachable)
- `ENABLE_HSTS=true` only when the API itself is served over HTTPS (or you intentionally want HSTS from the app)

Full commentary: [`.env.example`](../../.env.example).

### Production fail-fast (backend will refuse to start)

When `ENVIRONMENT` is `production`, `prod`, or `staging`, the API exits on:

| Check | Failure message (substring) |
|-------|-----------------------------|
| Short / missing `SECRET_KEY` | `SECRET_KEY must be set and at least 32 characters` |
| Missing `FERNET_KEY` | `FERNET_KEY must be set` |
| Invalid Fernet material | `FERNET_KEY must be a valid url-safe base64-encoded` |
| `DATABASE_URL` is sqlite | `DATABASE_URL must not use sqlite` |
| CORS wildcard | `ALLOWED_ORIGINS must not include '*'` |
| Refresh tokens + Redis down | `ENABLE_REFRESH_TOKENS is set but Redis is unreachable` |
| Alembic migration failure | Entrypoint exits non-zero (does not serve traffic) |

### Example `.env` fragment (replace placeholders)

```bash
POSTGRES_PASSWORD=replace-with-strong-password
SECRET_KEY=replace-with-openssl-rand-hex-32-output
FERNET_KEY=replace-with-fernet-generate-key-output

PUBLIC_WEB_URL=https://sdr.example.com
ALLOWED_ORIGINS=https://sdr.example.com
ALLOWED_HOSTS=sdr.example.com,localhost,127.0.0.1,backend

ALLOW_SELF_REGISTRATION=false
OPENAI_API_KEY=sk-...
# PINECONE_API_KEY=...
# PINECONE_ENVIRONMENT=...
```

For a local smoke-test of the prod compose file without a domain:

```bash
PUBLIC_WEB_URL=http://localhost:3000
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
ALLOWED_HOSTS=localhost,127.0.0.1,backend
```

---

## 3. Deploy

```bash
cd /path/to/security-review-app

docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```

What happens:

1. Images build for `backend` and `frontend` (Next.js **standalone**, no source mounts).
2. Postgres and Redis start with named volumes (`postgres_data`, `redis_data`, `uploads_data`).
3. Backend entrypoint runs **`alembic upgrade head`** (fails the container if migrations fail), then gunicorn/uvicorn (`UVICORN_WORKERS`).

### Alembic revisions (current head)

| Revision | Purpose |
|----------|---------|
| `20260422_baseline` | Core schema + `analyses.user_id`, `users.token_version` |
| `20260422_audit_logs` | Append-only `audit_logs` |
| `20260929_documents_user_id` | `documents.user_id` for document tenancy |

Useful commands:

```bash
docker compose -f docker-compose.prod.yml --env-file .env ps
docker compose -f docker-compose.prod.yml --env-file .env logs -f backend
docker compose -f docker-compose.prod.yml --env-file .env logs -f frontend
docker compose -f docker-compose.prod.yml --env-file .env exec backend alembic current
```

---

## 4. Verify

```bash
curl -sS http://127.0.0.1:8000/health/live
curl -sS http://127.0.0.1:8000/health/ready
```

Expect live/ready JSON with database healthy. Redis and vector status are reported on ready.

Then open the UI:

- Browser: `PUBLIC_WEB_URL` (or `http://localhost:3000`)
- Login: `/login`
- Prefer the **frontend origin** so `/api/*` stays same-origin (HttpOnly cookie auth)

Prometheus scrape (optional): set `METRICS_TOKEN` in production. Without it,
`GET /metrics` returns **404** in production-like environments. Scrape with:

```bash
curl -fsS -H "Authorization: Bearer $METRICS_TOKEN" http://127.0.0.1:8000/metrics
```

Prefer binding scrapes to localhost / private network in addition to the token.

Quick smoke (live + ready):

```bash
BACKEND_URL=http://127.0.0.1:8000 ./backend/scripts/smoke.sh
```

---

## 5. Create the first admin

Production does **not** bootstrap `admin`/`admin`. Create an operator:

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec -it backend \
  python scripts/create_admin.py --email admin@example.com --name "Operator" --role admin
```

Enter the password when prompted (or pipe stdin / set `ADMIN_PASSWORD` for
non-interactive use — never put the password on the argv).

Details: [ADMIN_BOOTSTRAP.md](ADMIN_BOOTSTRAP.md).

Keep `ALLOW_SELF_REGISTRATION=false`. Add further users from **Settings → Users** as a superuser.

---

## 6. TLS and reverse proxy

Compose publishes plain HTTP on `3000` / `8000`. For real production:

1. Put a reverse proxy (Caddy, nginx, Traefik, cloud LB) in front of the VM.
2. Terminate TLS at the proxy; forward to `127.0.0.1:3000` for the UI.
3. Set `PUBLIC_WEB_URL` and `ALLOWED_ORIGINS` to the **https** origin users type in the browser.
4. Set `ALLOWED_HOSTS` to the public hostname (and keep `backend` for internal Docker DNS).
5. Set `ENABLE_HSTS=true` only if clients hit the **API** over HTTPS (or if the proxy forwards in a way that makes HSTS from the app correct). Many setups send HSTS from the proxy instead — pick one place.

Do not expose Postgres or Redis ports publicly. Prod compose keeps them internal to the Docker network.

---

## 7. Day-2 operations

### Upgrade / rebuild

```bash
git pull
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```

Migrations run again on backend start via `docker-entrypoint.sh`. If Alembic
fails, the backend container exits — fix the schema/migration before traffic resumes.

### Multi-worker behaviour

With `UVICORN_WORKERS` > 1:

- In-flight analyses are **not** bulk-failed on every process start (that would kill live work on sibling workers).
- Analyses stuck in `pending`/`processing` longer than **20 minutes** are failed once at startup and every **5 minutes** thereafter.
- Prefer raising `GUNICORN_TIMEOUT` if local LLM reviews routinely exceed 2 minutes of wall time inside a single worker request path; long analyses still run as background tasks.
- Superusers can also call `POST /api/analysis/cleanup-stuck-analyses`.

### Document / analysis tenancy

- New uploads and URL fetches stamp `documents.user_id` and `analyses.user_id`.
- Legacy rows with **null** `user_id` are visible only to **superusers** until backfilled.
- Optional backfill after upgrade (review on staging first):

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec backend \
  python -m scripts.backfill_document_owners --dry-run

docker compose -f docker-compose.prod.yml --env-file .env exec backend \
  python -m scripts.backfill_document_owners
```

Documents with conflicting analysis owners are left null (superuser-only until manually assigned).

### Backup

Use [BACKUP_RESTORE.md](BACKUP_RESTORE.md). With the prod file:

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec -T db \
  pg_dump -U postgres -Fc security_review > backup-$(date +%Y%m%d).dump
```

Store dumps off-host. Verify a restore on staging before cut-over.

### Secrets

Rotate JWT / Fernet keys per [SECRETS_ROTATION.md](SECRETS_ROTATION.md).
Changing `SECRET_KEY` invalidates existing JWTs; Fernet rotation uses `FERNET_KEY_PREVIOUS`.

### Health / SLOs

See [SLO.md](SLO.md). Probe `/health/live` and `/health/ready` from your monitor.

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Backend exits: `SECRET_KEY must be set…` | Short or missing key | Set `SECRET_KEY` ≥32 chars in `.env`, recreate backend |
| Backend exits: `FERNET_KEY must be set` / invalid Fernet | Missing or non-Fernet string | Generate with `Fernet.generate_key()` |
| Backend exits: `DATABASE_URL must not use sqlite` | Wrong DB URL in prod | Use Postgres URL (Compose sets this automatically) |
| Backend exits: `ALLOWED_ORIGINS must not include '*'` | Wildcard CORS | List explicit https origins |
| Backend exits: Alembic error | Migration failed | `docker compose … logs backend`; fix DB / migration; restart |
| Backend exits: `SKIP_ALEMBIC` in prod | Env forbids skip | Unset `SKIP_ALEMBIC` (not allowed when `ENVIRONMENT` is production/staging) |
| Backend exits: Redis unreachable with refresh enabled | `ENABLE_REFRESH_TOKENS=true` but Redis down | Fix Redis or set `ENABLE_REFRESH_TOKENS=false` |
| Backend restarts / Alembic fails on first boot | Postgres not ready yet | Prod compose waits for `db`/`redis` healthy; check `POSTGRES_PASSWORD` and `db` logs |
| UI loads but login / API fails | Wrong `PUBLIC_WEB_URL` / `ALLOWED_ORIGINS` | Match exact browser origin (scheme + host + port) |
| `/health/ready` unhealthy DB | Postgres not up or wrong password | Check `db` logs; confirm `POSTGRES_PASSWORD` |
| Analysis hangs after restart | Rare orphan row | Wait for stuck cleanup (~20 min) or `POST /api/analysis/cleanup-stuck-analyses` as superuser |
| Document 404 for old uploads | Null `documents.user_id` | Backfill ownership or access as superuser |
| Analysis / RAG weak | No Pinecone or `SKIP_STARTUP_INDEXING=true` | Set Pinecone env; clear skip flag; restart |
| Cookie auth weird when hitting `:8000` | Cross-origin cookies | Use UI on `:3000` / `PUBLIC_WEB_URL` only |

Logs:

```bash
docker compose -f docker-compose.prod.yml --env-file .env logs --tail=200 backend
```

---

## Checklist (first production host)

- [ ] `.env` created from `.env.example`, mode `600`
- [ ] Required secrets set (`POSTGRES_PASSWORD`, `SECRET_KEY`, `FERNET_KEY`)
- [ ] `PUBLIC_WEB_URL` / `ALLOWED_ORIGINS` / `ALLOWED_HOSTS` match the public URL
- [ ] `ALLOW_SELF_REGISTRATION=false`
- [ ] `docker compose -f docker-compose.prod.yml --env-file .env up -d --build`
- [ ] `alembic current` shows head (`20260929_documents_user_id` or later)
- [ ] `/health/live` and `/health/ready` OK
- [ ] First admin created via `create_admin.py`
- [ ] TLS proxy in place (if public)
- [ ] At least one Postgres backup verified ([BACKUP_RESTORE.md](BACKUP_RESTORE.md))
- [ ] LLM (and Pinecone if needed) keys configured
- [ ] Legacy document ownership backfilled if migrating existing data
