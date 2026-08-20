# Operator bootstrap (first admin)

Create the first admin after deploying:

```bash
cd backend
# Password is read from stdin (never pass on argv)
python scripts/create_admin.py
```

Then set `ALLOW_SELF_REGISTRATION=false` (default) and use Settings → Users
(as a superuser) to create additional accounts.

Rotate secrets per [docs/ops/SECRETS_ROTATION.md](SECRETS_ROTATION.md) before any
shared deployment.
