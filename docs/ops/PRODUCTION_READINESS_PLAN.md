# Production Readiness Plan

Owner: engineering
Status: Phase 1 complete (code-side) — secrets rotation pending by operator
Last updated: 2026-04-22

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
integrations (Confluence / Jira / Notion / SharePoint / Pinecone / LLM
providers), Next.js frontend (auth flow, env handling, security headers,
build config), Docker / Compose / entrypoints, observability (logs, metrics,
tracing, health), test suite, and CI/CD.

---

## Phase 1 — Stop shipping a footgun (P0, BLOCKER)

Goal: a fresh clone + `./start-backend.sh` yields a server that cannot
trivially authenticate attackers and that does not leak secrets the moment
it is started.

Status: **code changes complete**; a short list of operator actions remain.

### 1.1 Real authentication — DONE

- `backend/app/services/user_service.py` (new) — bcrypt hashing (rounds=12
  by default, configurable via `BCRYPT_ROUNDS`), password policy
  (≥12 chars, mixed case, digit, ≤72 UTF-8 bytes), constant-time
  verification, dummy-verify on the unknown-email path so timing does not
  leak user existence, automatic rehash on login when cost factor changes.
- `backend/app/database.py` — `users` table extended with `password_hash`,
  `is_active`, `is_superuser`; `init_db` now runs portable `ALTER TABLE`
  DDL that works on both Postgres and SQLite (and back-compat MySQL).
- `backend/app/routers/auth.py` — full rewrite. Real JSON `/login` with
  email+password, real `/register` gated behind `ALLOW_SELF_REGISTRATION`
  (default **false**), JWT validated with proper expiry + audience
  handling, `get_current_user` now hits the DB and refuses deactivated
  users, `require_superuser` dependency available, `SECRET_KEY`
  rejected at startup if shorter than 32 chars.
- `backend/app/security.py` — unsafe `sanitize_input` (blacklist) removed;
  home-rolled SHA-based `hash_password` / `verify_password` removed. The
  remaining helpers are tiny and review-complete.
- `backend/scripts/create_admin.py` — safe admin bootstrap / password
  reset CLI; reads password from stdin or env (never from argv).
- `backend/tests/unit/test_auth_real.py` (new) — 16 end-to-end tests
  against the real FastAPI app + in-memory SQLite: login success / failure
  paths, `/me` behaviour, registration gating, password hashing and policy
  invariants. Plus `test_security.py` rewritten, `test_auth.py` trimmed
  to a smoke test. All 52 touched tests pass.

### 1.2 Mock backend removal — DONE

- `backend/main.py` (mock entry point) deleted.
- `start-backend.sh`, `start-debug.sh`, `stop-debug.sh`: updated to only
  ever launch `app.main:app`, generate a real `SECRET_KEY` into local
  `.env` (so dev works without manual edits), and stop referencing the
  deleted mock in diagnostics.

### 1.3 Git hygiene — DONE (code) / **TODO (operator)**

- `.gitignore` now denies `backend/encryption.key`, `backend/*.db`,
  `backend/coverage.xml`, `backend.log`, `cloud-sql-proxy.log`,
  `service-account.json`, `__pycache__/`, `.pytest_cache/`, `.next/`.
- `docs/ops/SECRETS_ROTATION.md` (new) is the step-by-step runbook to:
  1. Rotate every exposed credential (LLM keys, Pinecone, Atlassian,
     SharePoint, Fernet key).
  2. Wipe committed `.db` / `.key` artefacts from history with
     `git-filter-repo`.
  3. Re-push and coordinate team re-clone.
  4. Install a pre-commit hook (`detect-secrets` or `gitleaks`) to keep
     this from reoccurring.

**Operator action still required** before production use — ship the
rotations per that runbook.

---

## Phase 2 — Make it actually operable (P1, MUST-FIX)

Goal: we can deploy the system somewhere, monitor it, and recover it
without reading source code.

### 2.1 Real migrations (Alembic)

- Adopt Alembic. Make `app.database.init_db`'s ad-hoc `ALTER TABLE` block
  idempotent-but-deprecated (already labelled `TODO Phase 2`). Generate a
  baseline migration from current ORM metadata; subsequent schema changes
  must go through Alembic.
- Add a `docker-entrypoint.sh` step: `alembic upgrade head` before
  starting uvicorn in prod containers.
- Remove startup-time DDL from the request path.

### 2.2 Centralised config

- Introduce `app/config.py` (already stubbed in tree) using Pydantic
  Settings. All `os.getenv` calls migrate to `settings.*`. Validate
  required values at startup (fail fast on a missing `SECRET_KEY`,
  `DATABASE_URL`, `FERNET_KEY` in prod).
- Distinguish dev / staging / prod via a single `ENVIRONMENT` enum and
  branch security knobs (debug routes, docs exposure, CORS wildcard)
  from that single value, not via scattered `DEBUG` / `os.getenv` checks.

### 2.3 Security middleware tightening

- CORS: replace any `allow_origins=["*"]` with an explicit list from
  config. Block `allow_credentials=True` with `*`.
- Trusted Host: enforce `TrustedHostMiddleware` in prod.
- Headers: keep `X-Content-Type-Options: nosniff`, `Referrer-Policy:
  strict-origin-when-cross-origin`, `X-Frame-Options: DENY`, tight CSP
  (`default-src 'self'`, add hashes/nonces for inline scripts). Drop
  `X-XSS-Protection` (obsolete / harmful in modern browsers — note the
  test helper in `tests/conftest.py::assert_security_headers` still
  asserts it, remove on cut-over).
- Enforce HSTS (`max-age=31536000; includeSubDomains; preload`) when
  `ENVIRONMENT != "dev"`.
- Rate limiting: lock down not just `/login` but also `/register`, any
  credential-decryption path, and any endpoint that issues LLM calls.

### 2.4 JWT hardening

- Add `aud` and `iss` claims; verify them explicitly on decode.
- Short-lived access tokens (≤30 min) + refresh tokens stored httponly +
  rotating JTI blacklist on logout (Redis). If a full refresh flow is
  out of scope near-term, at minimum ship token revocation on password
  change.
- Support asymmetric signing (RS256) via keys in the secret store to
  enable JWT validation in other services without sharing HS256 secret.

### 2.5 Credential encryption key rotation

- `app/credentials_service.py` currently uses a single Fernet key. Move
  to `MultiFernet([current, previous])` so the key can be rotated in
  place, and document the rotation cadence in
  `docs/ops/SECRETS_ROTATION.md` (already started there).
- Load the Fernet key from a secret store (GCP Secret Manager / AWS
  Secrets Manager / Vault), not from disk, in prod.

### 2.6 Observability

- Structured JSON logs in prod with request id + user id + route +
  latency + status; the plumbing is mostly already there. Ensure logs
  never include request bodies for `/login`, `/register`,
  `/api/credentials/*`.
- `/health/live` (no deps) and `/health/ready` (DB + Redis + vector DB
  dependency probe) as distinct endpoints. Scripts already hit
  `/health/live` for fast readiness; enforce the split in the app.
- Add a `/metrics` Prometheus endpoint (latency histograms per route,
  login success/failure counters, integration error rates).
- Adopt OpenTelemetry SDK (traces at least for FastAPI request spans and
  outbound HTTP / SQLAlchemy spans). Ship to Tempo/Jaeger/Cloud Trace
  based on deployment target.

### 2.7 Docker/infra cleanup

- One multi-stage `backend/Dockerfile` that runs as non-root, pins a
  distro, and only includes runtime deps.
- `docker-compose.yml` for local dev only; `docker-compose.prod.yml`
  (already stubbed) for prod, with no bind-mounted source and no `:latest`
  tags.
- Drop the repo's habit of persisting SQLite DBs next to source. If a
  dev persistent DB is wanted, mount a named volume.
- Frontend: keep a `Dockerfile` that produces a standalone Next.js
  output and a separate `Dockerfile.dev` for local iteration.

---

## Phase 3 — Reliability & quality (P2, SHOULD-FIX)

### 3.1 Test suite rehabilitation

- 52 unit tests currently fail on `main`. Root causes:
  - Tests call route functions directly (e.g. `await chat_with_assistant(request, mock_db)`)
    bypassing middleware. `slowapi` now rejects these as not being
    `starlette.Request` instances. Fix by switching those tests to
    `TestClient` (`client.post(...)`).
  - Tests hit non-prefixed URLs (`/api-keys` instead of `/api/api-keys`);
    routers are mounted under `/api`.
  - Tests mock out `app.security.hash_password` / `sanitize_input` that
    we removed; retarget to `user_service` or drop.
  - A handful of tests commit state to real on-disk SQLite files (e.g.
    `test_db_leaks.db`), which is also the source of the previously
    committed `*.db` artifacts. Move them to per-test tmpdirs.
- Reintroduce `tests/integration/test_database.py` as a proper
  integration test using the Postgres service spun up in compose.
- Target ≥70% coverage on `app/services/*` and `app/routers/*` before
  declaring v1.

### 3.2 CI/CD

- GitHub Actions workflow:
  - `backend-ci`: `ruff check`, `ruff format --check`, `mypy`, `pytest`
    (unit) with a Postgres service for integration tests; upload
    coverage.
  - `frontend-ci`: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`.
  - `security-ci`: `gitleaks`, `trivy fs .`, `bandit -r backend/app`,
    `pip-audit`, `npm audit --audit-level=high`.
  - `publish-images`: build & push backend + frontend images on tags,
    signed with sigstore / cosign.
- Required status checks on `main`; dependabot + renovate weekly.

### 3.3 Integration resilience

- Every outbound call (LLM providers, Atlassian, Notion, SharePoint,
  Pinecone) needs:
  - explicit timeouts (connect + read),
  - bounded retry with exponential backoff + jitter,
  - a circuit breaker so one bad integration does not saturate the
    backend.
- Credential scoping: per-user tokens must not be usable from background
  jobs of other users. Audit `indexing_service.py` and
  `knowledge_integrations.py` for places that assume a global account.
- Add a disabled-integration fallback so the `/analyse` path still
  returns a partial result when a vector store is down.

### 3.4 Frontend hardening

- Stop putting JWTs in `localStorage`. Move to httponly, SameSite=lax
  cookies; backend sets and reads them. This requires a small backend
  change (`Set-Cookie` on `/login`, strip `Authorization: Bearer` path).
- API client: central `fetch` wrapper with automatic 401 handling
  (redirect to `/login`) and error boundary translation.
- Turn on `next.config.js` security headers (CSP / HSTS / frame-ancestors
  none) in prod; already partially configured.
- Remove dev `NEXT_PUBLIC_DEBUG_MODE` from prod builds entirely.

### 3.5 Data handling

- Input size caps on all endpoints (FastAPI `max_upload_size`,
  per-endpoint body size limits).
- File upload service: virus-scan hook (ClamAV or a provider) before
  persisting; reject obvious abuse (executables, huge files) early.
- Backups: document Postgres backup/restore plan. Verify restore at
  least once before declaring prod-ready.

---

## Phase 4 — Polish (P3, NICE-TO-HAVE)

- SSO via OIDC (Google / Okta). Keep local password login behind an
  `ALLOW_LOCAL_LOGIN` flag.
- API versioning under `/api/v1/*`.
- Async background tasks moved to a real queue (Celery / RQ / Dramatiq)
  instead of in-process tasks.
- Admin UI: user management, integration health, job history, audit log.
- Fine-grained RBAC (today it is effectively `is_superuser` or not).
- Audit log of sensitive events (auth, credential decryption, admin
  actions) persisted to a separate append-only store.

---

## What we deliberately did **not** change in Phase 1

- We did not touch any integration service internals. Deep changes to
  `knowledge_integrations.py` / `vector_service.py` belong in Phase 3.
- We did not rewrite the existing failing unit tests in other modules —
  they are covered under Phase 3.1 and were pre-existing before this
  work.
- We did not change the middleware header set in `app/main.py`; the
  deprecation of `X-XSS-Protection` is queued for Phase 2.3 so we can do
  it together with the CSP tightening.
- We did not migrate to Alembic — Phase 2.1. The `init_db` ALTERs are
  explicitly labelled as a temporary bridge.

---

## Operator actions required before the first production deploy

These are outside the code and must be done by a human with access to
the secret store and the git remote:

1. **Run `docs/ops/SECRETS_ROTATION.md` top to bottom.** Until that is
   done, every LLM key / integration token that has ever been in
   `backend/.env` in this repo must be considered compromised.
2. **Remove the committed `*.db` and `encryption.key` files from git
   history** (same runbook). A simple `git rm` is not sufficient — the
   blobs survive in `origin`.
3. **Provision a secret store** and populate `SECRET_KEY`, `FERNET_KEY`,
   `DATABASE_URL`, and integration credentials there. Do not store them
   on disk in prod hosts.
4. **Create the first admin user** with `python backend/scripts/create_admin.py`
   (reads password from stdin; never from argv).
5. **Disable self-registration** in prod by leaving
   `ALLOW_SELF_REGISTRATION` unset (default) or explicitly `false`.

---

## Acceptance gate — "prod-ready v1"

Before flipping the flag, all of the following must be true:

- [ ] Phase 1 and Phase 2 items above are shipped and reviewed.
- [ ] CI is green on `main` with the pipelines from 3.2.
- [ ] Secrets rotated; history scrubbed; pre-commit secret scanner
      installed.
- [ ] Alembic migrations run cleanly on a fresh Postgres.
- [ ] At least one full restore from backup has been performed in
      staging.
- [ ] Rate-limit + auth integration tests pass end-to-end.
- [ ] SLO document exists (availability target, latency budgets,
      error budget, on-call rotation).
- [ ] One security review pass (internal or external) signed off.
