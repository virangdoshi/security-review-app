# Operator bootstrap (first admin)

Production-like environments do **not** create a default admin. Create one after
the API is up and migrations have applied.

## Compose (production)

```bash
docker compose -f docker-compose.prod.yml --env-file .env exec -it backend \
  python scripts/create_admin.py \
    --email admin@example.com \
    --name "Operator" \
    --role admin
```

Password is read from the prompt, stdin, or `ADMIN_PASSWORD` — never put it on
the command line. Existing users are left alone unless you pass
`--reset-password` (also bumps `token_version` and revokes JWTs).

Full deploy context: [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md).

## Local / virtualenv

From `backend/` with `DATABASE_URL` set:

```bash
python -m scripts.create_admin \
  --email admin@example.com \
  --name "Operator" \
  --role admin
```

## After bootstrap

Keep `ALLOW_SELF_REGISTRATION=false`. As a superuser, use **Settings → Users** to:

- Create additional accounts
- Activate / deactivate users (deactivate bumps `token_version` and revokes JWTs)
- Review recent audit activity (`GET /api/users/audit`)

## Local / development default

Outside production-like environments, startup may ensure a bootstrap admin
(`admin` / `admin` by default — see `BOOTSTRAP_*` in `.env.example`). **Change
that password before any shared use.**

## Auth reminder

- Browser: sign in at `/login` (HttpOnly cookie via the UI origin)
- Scripts: `POST /api/auth/login/token` → `Authorization: Bearer …`

Rotate secrets per [SECRETS_ROTATION.md](SECRETS_ROTATION.md) before any shared
deployment. Checklist: [PRODUCTION_READINESS_PLAN.md](PRODUCTION_READINESS_PLAN.md).
