# Contributing

Thanks for improving Security Design Review Assistant.

## Before opening a pull request

1. Start from the current `main` branch and keep each change focused.
2. Never commit `.env` files, credentials, database snapshots, uploads, or generated build output.
3. Update tests and user-facing documentation when behavior or configuration changes.
4. Run the relevant checks:

   ```bash
   cd frontend && npm ci && npm run lint && npm run type-check && npm run build
   cd backend && pip install -r requirements.txt -r requirements-test.txt && pytest
   ```

5. Use clear commit and pull-request descriptions that explain the security and operational impact of a change.

## Reporting security issues

Do not open a public issue for a vulnerability. Follow [SECURITY.md](SECURITY.md) instead.

## Pull requests

Describe the problem, the approach, validation performed, and any migration or deployment steps. Keep secrets out of screenshots, logs, fixtures, and issue comments.
