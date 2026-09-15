# Production deployment (Docker Compose on a VM)

Step-by-step guide to run this app in a production-style setup on a single host using [`docker-compose.prod.yml`](../../docker-compose.prod.yml).

This is the supported on-prem path. Kubernetes / Helm charts are not shipped; map the same four services (`frontend`, `backend`, `db`, `redis`) yourself if you need orchestrators.

Related runbooks:

- [ADMIN_BOOTSTRAP.md](ADMIN_BOOTSTRAP.md) — first admin user
- [BACKUP_RESTORE.md](BACKUP_RESTORE.md) — Postgres dump / restore
- [SECRETS_ROTATION.md](SECRETS_ROTATION.md) — rotate `SECRET_KEY` / `FERNET_KEY`
- [SLO.md](SLO.md) — health targets and on-call notes
- [PRODUCTION_READINESS_PLAN.md](PRODUCTION_READINESS_PLAN.md) — hardening checklist (Phases 1–4)

---

## 1. Prerequisites

| Requirement | Notes |
|-------------|--------|
| Linux VM (or similar) | Enough disk for Postgres volume + uploads |
| Docker Engine + Compose v2 | `docker compose version` |
| Open ports | `3000` (UI), `8000` (API) on localhost or behind a reverse proxy |
| LLM API key | At least one of OpenAI / Anthropic / Gemini (env or Settings UI after login) |
| Optional | Pinecone keys for full vector RAG / startup indexing |

Do **not** use [`docker-compose.yml`](../../docker-compose.yml) for shared production: that file uses bind mounts and the frontend **dev** image.

---

## 2. Environment preparation

From the repository root:

```bash
cp .env.example .env
chmod 600 .env
```

Edit `.env`. Values below are what **`docker-compose.prod.yml`** and production fail-fast checks expect.

### Required

| Variable | Purpose |
|----------|---------|
| `POSTGRES_PASSWORD` | Password for the Compose `db` service (also embedded in backend `DATABASE_URL`) |
| `SECRET_KEY` | JWT signing; **≥ 32 characters** |
| `FERNET_KEY` | Encrypts integration / user API credentials at rest |
| `ALLOWED_ORIGINS` | Browser origins allowed for CORS (must include the UI URL; **no `*`**) |
| `PUBLIC_WEB_URL` | Browser-facing UI origin (e.g. `https://sdr.example.com`). Build arg for Next.js |

Generate secrets (run on a trusted machine; paste into `.env`):

```bash
# SECRET_KEY (≥32 chars)
openssl rand -hex 32

# FERNET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### Strongly recommended

| Variable | Purpose |
|----------|---------|
| `ALLOWED_HOSTS` | TrustedHost list (API hostname(s), plus `backend` for in-Compose DNS) |
| `ALLOW_SELF_REGISTRATION=false` | Default; keep false on shared hosts |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | Server-side LLM defaults |
| `PINECONE_API_KEY`, `PINECONE_ENVIRONMENT` | Required for full ingest / analysis RAG |
| `UVICORN_WORKERS` | Backend workers (Compose prod default: `2`) |

### Set by Compose (do not fight these)

`docker-compose.prod.yml` forces:

- `ENVIRONMENT=production`
- `DEBUG=false`
- `APPLY_LEGACY_SCHEMA_ALTERS=false` (Alembic only)
- `DATABASE_URL=postgresql://postgres:${POSTGRES_PASSWORD}@db:5432/security_review`
- `REDIS_URL=redis://redis:6379/0`
- Frontend build `INTERNAL_API_URL=http://backend:8000` (server-side `/api` rewrite)

Optional: `SKIP_STARTUP_INDEXING=true` if Pinecone is not configured yet (API still starts; RAG features limited).

Full commentary: [`.env.example`](../../.env.example).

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

For local smoke-test of the prod compose file without a domain:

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
3. Backend entrypoint runs **`alembic upgrade head`**, then gunicorn/uvicorn (`UVICORN_WORKERS`).

Useful commands:

```bash
docker compose -f docker-compose.prod.yml --env-file .env ps
docker compose -f docker-compose.prod.yml --env-file .env logs -f backend
docker compose -f docker-compose.prod.yml --env-file .env logs -f frontend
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
- Login path: `/login`
- Prefer the **frontend origin** so `/api/*` stays same-origin (HttpOnly cookie auth)

Prometheus scrape (optional): `GET http://127.0.0.1:8000/metrics`

---

## 5. Create the first admin

Production does **not** bootstrap `admin`/`admin`. Create an operator:

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec -it backend \
  python scripts/create_admin.py --email admin@example.com --name "Operator" --role admin
```

Enter the password when prompted (or pipe stdin / set `ADMIN_PASSWORD` for non-interactive use — never put the password on the argv).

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

Do not expose Postgres or Redis ports publicly. Prod compose already keeps them internal to the Docker network.

---

## 7. Day-2 operations

### Upgrade / rebuild

```bash
git pull
docker compose -f docker-compose.prod.yml --env-file .env up -d --build
```

Migrations run again on backend start via `docker-entrypoint.sh`.

### Backup

Use [BACKUP_RESTORE.md](BACKUP_RESTORE.md). With the prod file, prefix Compose commands with `-f docker-compose.prod.yml --env-file .env`, for example:

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec -T db \
  pg_dump -U postgres -Fc security_review > backup-$(date +%Y%m%d).dump
```

Store dumps off-host. Verify a restore on staging before cut-over.

### Secrets

Rotate JWT / Fernet keys per [SECRETS_ROTATION.md](SECRETS_ROTATION.md). Changing `SECRET_KEY` invalidates existing JWTs; Fernet rotation uses `FERNET_KEY_PREVIOUS`.

### Health / SLOs

See [SLO.md](SLO.md). Probe `/health/live` and `/health/ready` from your monitor.

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| Backend exits: `SECRET_KEY must be set and at least 32 characters` | Short or missing key | Set `SECRET_KEY` ≥32 chars in `.env`, recreate backend |
| Backend exits: `FERNET_KEY must be set` | Missing Fernet key | Generate and set `FERNET_KEY` (file-generated keys are forbidden in prod) |
| Backend exits: `ALLOWED_ORIGINS must not include '*'` | Wildcard CORS | List explicit https origins |
| UI loads but login / API fails | Wrong `PUBLIC_WEB_URL` / `ALLOWED_ORIGINS` | Match the exact browser origin (scheme + host + port) |
| `/health/ready` unhealthy DB | Postgres not up or wrong password | Check `db` logs; confirm `POSTGRES_PASSWORD` matches |
| Analysis / RAG weak or indexing skipped | No Pinecone or `SKIP_STARTUP_INDEXING=true` | Set Pinecone env or configure later; clear skip flag and restart |
| Cookie auth weird when hitting `:8000` in browser | Cross-origin cookies | Use UI on `:3000` / `PUBLIC_WEB_URL` only |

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
- [ ] `/health/live` and `/health/ready` OK
- [ ] First admin created via `create_admin.py`
- [ ] TLS proxy in place (if public)
- [ ] At least one Postgres backup verified ([BACKUP_RESTORE.md](BACKUP_RESTORE.md))
- [ ] LLM (and Pinecone if needed) keys configured
