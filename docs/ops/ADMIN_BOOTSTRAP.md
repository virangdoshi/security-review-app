# Operator bootstrap (first admin)

Create the first admin after deploying:

```bash
cd backend
# Password is read from stdin (never pass on argv)
python scripts/create_admin.py
```

Then keep `ALLOW_SELF_REGISTRATION=false` (default) and use **Settings → Users**
(as a superuser) to:

- Create additional accounts
- Activate / deactivate users (deactivate bumps `token_version` and revokes JWTs)
- Review recent **audit** activity (`GET /api/users/audit`)

## Local / development default

Outside production-like environments, startup may ensure a bootstrap admin
(`admin` / `admin` by default — see `BOOTSTRAP_*` in `.env.example`). **Change
that password before any shared use.**

## Auth reminder

- Browser: http://localhost:3000/login (HttpOnly cookie)
- Scripts: `POST /api/auth/login/token` → Bearer header

Rotate secrets per [SECRETS_ROTATION.md](SECRETS_ROTATION.md) before any shared
deployment. Deploy steps: [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md).
Production checklist: [PRODUCTION_READINESS_PLAN.md](PRODUCTION_READINESS_PLAN.md).
