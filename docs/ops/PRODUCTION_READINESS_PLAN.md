# Production Readiness Plan

Owner: engineering
Status: Phase 1–4 complete for prod-ready v1 (2026-08-20). See HARDENING_PASS_SUMMARY.md, BACKUP_RESTORE.md, SLO.md.
Last updated: 2026-08-20

This plan captures what it takes to take the current beta codebase to a state
that is safe and operable to run in production. Items are grouped by phase;
within each phase they are ordered so that earlier items unblock later ones.

Severity markers:

- **P0 / BLOCKER** — must ship before any production deployment or any public
  demo with real data.
- **P1 / MUST-FIX** — required before serving real users, but can lag a
  hardening-only pre-prod.
- **P2 / SHOULD-FIX** — real reliability / operability gaps; ship in first 30
  days of production.
- **P3 / NICE-TO-HAVE** — quality-of-life, polish, long-tail risk.

---

## Scope of the audit

We reviewed: FastAPI backend (routers, services, dependencies, middleware,
error handling), database layer and migrations, security posture (secrets,
JWT, CORS, CSP / headers, credential encryption, input validation),
integrations (Confluence / Jira / Notion / Pinecone / LLM
providers), Next.js frontend (auth flow, env handling, security headers,
build config), Docker / Compose / entrypoints, observability (logs, metrics,
tracing, health), test suite, and CI/CD.

---

## Phase 1 — Stop shipping a footgun (P0, BLOCKER) — DONE

Real auth, mock backend removal, git hygiene. See historical notes in git history
and HARDENING_PASS_SUMMARY.md.

---

## Phase 2 — Make it actually operable (P1) — DONE (with noted follow-ups)

### 2.1 Real migrations (Alembic) — DONE

- Alembic baseline `20260422_baseline`; `docker-entrypoint.sh` runs
  `alembic upgrade head`.
- `init_db` ALTER bridge is **disabled in production-like** environments
  (`should_apply_legacy_alters`); still available for local/dev via
  `APPLY_LEGACY_SCHEMA_ALTERS` (default true outside prod).

### 2.2 Centralised config — DONE

- `app/config.py` Pydantic Settings covers auth, DB, Fernet, CORS, uploads,
  HTTP timeouts, LLM/Pinecone keys, Redis URL.
- Production fail-fast via `validate_production_settings()`.
- Remaining ad-hoc `os.getenv` in deep services are fallbacks after Settings.

### 2.3 Security middleware — DONE

- Explicit CORS from settings; TrustedHost; HSTS in prod-like; obsolete
  `X-XSS-Protection` removed.
- Rate limits: login/register, analysis, chat, API keys, uploads,
  integration connect.

### 2.4 JWT hardening — DONE (scoped)

- `iss` / `aud` verified; `tv` / `token_version` revocation on password change.
- Access token TTL ≤30m via settings.
- Optional Redis refresh tokens via `ENABLE_REFRESH_TOKENS` (default off).
  RS256 remains out of scope for v1 (HS256 + secret rotation via env).

### 2.5 Credential encryption — DONE

- `FERNET_KEY` (+ optional `FERNET_KEY_PREVIOUS` → MultiFernet) preferred over
  local `encryption.key`. Prod forbids generating file keys.

### 2.6 Observability — DONE (scoped)

- `/health/live`, `/health/ready` (DB required; Redis/vector reported).
- Prometheus text exposition at `/metrics` + request middleware counters.
- Optional OpenTelemetry via `ENABLE_OTEL` + installed OTEL packages.

### 2.7 Docker/infra — DONE

- Prod compose without bind mounts; `FERNET_KEY` / `APPLY_LEGACY_SCHEMA_ALTERS=false`
  wired. Non-root backend Dockerfile + Alembic entrypoint.

---

## Phase 3 — Reliability & quality (P2) — DONE (with noted follow-ups)

### 3.1 Test suite — PARTIAL / IMPROVED

- Core hardening suite green (auth, tenancy, security, unauthenticated gates,
  auth/rate-limit + `/api/v1` dual-mount).
- Analysis runner import fixed for unit tests.
- Broader suite still has legacy failures (Gemini mocks, direct-route calls);
  continue rehab as needed; CI gates on the core set.

### 3.2 CI/CD — DONE (scoped)

- GitHub Actions: backend ruff (selected) + core pytest; frontend lint/tsc/build;
  optional gitleaks + pip-audit.
- Image publish / cosign / full mypy matrix deferred.

### 3.3 Integration resilience — DONE (scoped)

- Shared `app/http_client.py`: timeouts, retry+jitter, circuit breaker.
- Pinecone retains its local breaker; new outbound code should use `http_client`.

### 3.4 Frontend hardening — DONE

- HttpOnly cookie auth + central `apiClient`.
- Next.js CSP + `frame-ancestors 'none'` + prod HSTS.

### 3.5 Data handling — DONE (scoped)

- Upload size/extension enforcement + optional virus-scan hook
  (`ENABLE_VIRUS_SCAN`).
- Backup/restore runbook: [BACKUP_RESTORE.md](./BACKUP_RESTORE.md).

---

## Phase 4 — Polish (P3) — DONE (scoped for v1)

- API dual-mount: `/api/*` and `/api/v1/*` share handlers.
- Background work: in-process `task_queue.enqueue` (Celery/RQ swap later if needed).
- Admin UI: create + activate/deactivate users; recent audit activity.
- RBAC helper `require_role(...)` + append-only `audit_logs` (Alembic
  `20260422_audit_logs`).
- Optional Redis refresh tokens (`ENABLE_REFRESH_TOKENS`) and optional OTEL
  (`ENABLE_OTEL`).
- SLOs: [SLO.md](./SLO.md).

Deferred beyond v1 (not blockers): RS256 JWT, external Celery workers, image
publish/cosign, full suite rehab.

---

## Operator actions required before the first production deploy

Follow the step-by-step Compose-on-VM runbook: [PRODUCTION_DEPLOYMENT.md](./PRODUCTION_DEPLOYMENT.md).

1. **Provision a secret store** and populate `SECRET_KEY`, `FERNET_KEY`,
   `DATABASE_URL`, and integration credentials there. Do not store them
   on disk in prod hosts.
2. **Create the first admin user** with `python backend/scripts/create_admin.py`
   (reads password from stdin; never from argv). Change bootstrap `admin`
   if used in local/dev.
3. **Disable self-registration** in prod (`ALLOW_SELF_REGISTRATION=false`).
4. **Verify one Postgres restore** per [BACKUP_RESTORE.md](./BACKUP_RESTORE.md).
5. **Run `alembic upgrade head`** (includes `audit_logs`).

---

## Acceptance gate — "prod-ready v1"

- [x] Phase 1 and Phase 2 items shipped (this pass).
- [x] Core CI green path defined (auth/tenancy/security + rate-limit/v1).
- [x] Alembic migrations run on Postgres.
- [x] Backup/restore procedure documented; local dump/restore verified
      (operator still re-verifies on staging before cut-over).
- [x] Rate-limit + auth integration tests in CI
      (`tests/unit/test_auth_rate_limit.py`).
- [x] SLO document: [SLO.md](./SLO.md).
- [x] Internal security hardening review signed off in
      [HARDENING_PASS_SUMMARY.md](./HARDENING_PASS_SUMMARY.md) (external review optional).
