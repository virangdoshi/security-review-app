# Hardening Pass Summary

**Date:** 2026-08-20 (updated 2026-09-29)  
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
| Schema | `analyses.user_id`, `documents.user_id`, `users.token_version`, `audit_logs` |
| API | Dual-mount `/api/*` and `/api/v1/*` |
| Admin | Activate/deactivate users + audit activity feed |
| Auth extras | Optional Redis refresh (`ENABLE_REFRESH_TOKENS`); optional OTEL (`ENABLE_OTEL`) |
| Readiness | `/health/ready` returns **503** when DB is unhealthy |
| Metrics / chat | Dashboard metrics tenant-scoped; chat sessions require ownership |
| Ops | Prod Compose waits for healthy Postgres/Redis; Alembic fail-closed; `SKIP_ALEMBIC` refused in prod |

## Manual steps after deploy

1. Follow [PRODUCTION_DEPLOYMENT.md](./PRODUCTION_DEPLOYMENT.md) (secrets, compose, admin, TLS).
2. Confirm `alembic current` is at head (includes `20260929_documents_user_id`).
3. If upgrading an existing DB, run `python -m scripts.backfill_document_owners` (dry-run first).
4. Keep `ALLOW_SELF_REGISTRATION=false` in prod-like env.
5. Browsers: use the UI origin (`PUBLIC_WEB_URL` / `:3000`) so `/api/*` stays same-origin.

## Follow-ups (deferred beyond v1)

- RS256 JWT (HS256 + env secret rotation remains the v1 path)
- External Celery/RQ workers (in-process `task_queue` ships)
- Split `analysis_service.py` god-module
- Full unit-suite rehab beyond CI core set (stale Gemini / diagnostic N+1 demos)
- Image publish / cosign in CI
