# Going public (open-source release checklist)

Use this before flipping the GitHub repository from private to public.

## 1. Rotate secrets first (required)

Git history may contain previously committed material (see
[SECRETS_ROTATION.md](./SECRETS_ROTATION.md)): Fernet keys, `.env` API tokens,
local SQLite dumps. **Rotate every live credential before the repo is public.**
History scrub alone is not enough if keys are still valid.

## 2. Merge production hardening

Land the current production-hardening PR (Compose fail-closed, tenancy,
readiness probes, dependency patches, metrics token gate). Confirm CI is green.

## 3. Verify no secrets in the tip of `main`

```bash
# Should find only placeholders / examples
git grep -iE 'sk-[a-zA-Z0-9]{20,}|BEGIN (RSA |OPENSSH )?PRIVATE KEY' -- \
  ':!.env.example' ':!docs/**' || true
```

Keep `.env`, `encryption.key`, `*.db`, and `.venv*` out of git (see `.gitignore`).

## 4. Deploy checklist

Follow [PRODUCTION_DEPLOYMENT.md](./PRODUCTION_DEPLOYMENT.md): strong
`SECRET_KEY` / `FERNET_KEY`, `ALLOW_SELF_REGISTRATION=false`, TLS proxy,
admin via `create_admin.py`, optional `METRICS_TOKEN`.

## 5. Flip visibility

```bash
gh repo edit --visibility public --accept-visibility-change-consequences
```

Optional: enable Dependabot + secret scanning / push protection in GitHub
Settings → Code security.

## 6. After public

- Re-verify Dependabot alerts are closed or have open PRs.
- If history still contains old secrets, schedule a history rewrite (BFG / `git filter-repo`)
  **after** everyone re-clones — only if residual secret material remains.
