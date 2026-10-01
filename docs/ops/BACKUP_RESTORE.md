# Postgres backup and restore

## Scope

This runbook covers the Compose Postgres service used by this app
(`docker compose` service `db`, database name `security_review`).

## Backup (logical dump)

```bash
# Dev compose (docker-compose.yml)
docker compose exec -T db pg_dump -U postgres -Fc security_review > backup-$(date +%Y%m%d).dump

# Production-style compose
docker compose -f docker-compose.prod.yml --env-file .env exec -T db \
  pg_dump -U postgres -Fc security_review > backup-$(date +%Y%m%d).dump

# Or plain SQL
docker compose exec -T db pg_dump -U postgres security_review > backup-$(date +%Y%m%d).sql
```

Full deploy context: [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md).

Store dumps off-host (object storage). Retain at least 7 daily + 4 weekly.

## Restore (verify before calling prod-ready)

```bash
# Recreate empty DB if needed, then:
docker compose exec -T db pg_restore -U postgres -d security_review --clean --if-exists < backup-YYYYMMDD.dump
```

After restore:

1. `docker compose -f docker-compose.prod.yml --env-file .env exec backend alembic upgrade head`
   (or `cd backend && alembic upgrade head` against the restored DB)
2. Confirm `/health/ready` returns healthy
3. Log in as admin and open one historical analysis
4. If pre-dating `documents.user_id`, backfill ownership per [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)

## Acceptance

Before production cut-over, perform at least one full restore into a staging
Postgres and walk the checklist above.

Local verify (2026-08-20): `pg_dump -Fc` → restore into
`security_review_restore_verify` succeeded; tables restored; DB dropped after check.
