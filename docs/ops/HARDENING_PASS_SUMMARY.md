# Hardening Pass Summary

**Date:** 2026-08-20  
**Scope:** Full-system pass (auth + tenancy + architecture + platform)

## Breaking changes

1. **Browser API calls must use same-origin `/api/*`** via `frontend/lib/apiClient.ts` (cookies). Direct calls to `NEXT_PUBLIC_API_URL` from feature code are removed.
2. **Analyses are tenant-scoped** by `analyses.user_id`. List/get/delete/export/Jira/Confluence save only see the current user’s analyses (superusers excluded from the filter only where explicitly coded).
3. **Orphan routers removed:** `scheduler` and `vectorization` HTTP modules deleted (were never mounted).
4. **JWT claims:** tokens now include `iss`, `aud`, and `tv` (token version). Password changes via `user_service.set_user_password` bump `token_version` and revoke old JWTs.
5. **Error envelope:** HTTP and unhandled errors return `{ error: { code, message, request_id }, detail }` — clients should prefer `error.message` but `detail` remains for compatibility.
6. **Image processing** is explicitly disabled (missing `ConfluenceImageProcessor` no longer reports as available).
7. **Plaintext knowledge config files** (`./configs/*.json`) are refused.

## Architecture deltas

| Area | Change |
|------|--------|
| Frontend HTTP | Single `apiClient` / `apiJson`; `authHeaders.ts` and `axios` removed |
| Analysis runner | `services/analysis_runner.py` — services no longer import routers |
| Config | `app/config.py` Pydantic Settings (`get_settings()`) |
| Migrations | Alembic under `backend/alembic/` + `alembic upgrade head` in docker-entrypoint |
| Schema | `analyses.user_id`, `users.token_version`, `audit_logs` |
| API | Dual-mount `/api/*` and `/api/v1/*` |
| Admin | Activate/deactivate users + audit activity feed |
| Auth extras | Optional Redis refresh (`ENABLE_REFRESH_TOKENS`); optional OTEL (`ENABLE_OTEL`) |

## Manual steps after deploy

Local status (2026-08-20):

1. ~~Env keys~~ — `ENVIRONMENT`, `ALLOWED_ORIGINS`, `ALLOWED_HOSTS`, `JWT_*`, `ALLOW_SELF_REGISTRATION=false`, `FERNET_KEY` added to `.env` / `backend/.env`; root `SECRET_KEY` length fixed. Template updated in `.env.example`.
2. ~~Alembic~~ — Postgres via `docker compose up -d db`; `alembic upgrade head` applied through `20260422_audit_logs` (includes `analyses.user_id`, `users.token_version`, `audit_logs`).
3. ~~Admin~~ — Dev bootstrap admin ready (`email=admin`, superuser). Change password before any shared use.
4. Keep `ALLOW_SELF_REGISTRATION=false` in prod-like env.
5. Browsers: use Next.js on `:3000` (rewrite `/api/*` → backend already in `frontend/next.config.js`).

## Follow-ups (deferred beyond v1)

- RS256 JWT (HS256 + env secret rotation remains the v1 path)
- External Celery/RQ workers (in-process `task_queue` ships)
- Split `analysis_service.py` god-module
- Full unit-suite rehab beyond CI core set
- Image publish / cosign in CI
