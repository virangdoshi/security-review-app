# Security Policy

## Supported versions

Security fixes are applied to the default branch (`main`). If you run a fork or an older commit, rebase onto `main` before reporting that a fix is missing.

## Reporting a vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Prefer one of:

1. **GitHub private vulnerability reporting** — Security tab → “Report a vulnerability” on this repository (when enabled).
2. **Email the maintainer** — use the address on the [GitHub profile](https://github.com/virangdoshi) for the repo owner, with subject line `[security-review-app] vulnerability report`.

Include:

- Affected component (API route, auth, export, integrations, etc.)
- Impact (confidentiality / integrity / availability)
- Steps to reproduce or a minimal proof of concept
- Your suggested severity (optional)

You should receive an acknowledgement within **7 days**. We aim to share a remediation plan or fix timeline within **14 days** for confirmed issues.

## Scope

In scope: authentication/session handling, authorization and tenancy, secret/credential storage, document upload parsing, LLM prompt injection where it leads to data exposure or privilege issues, and dependency/supply-chain issues in this repository.

Out of scope: denial of service against third-party LLM providers, issues that require already-compromised admin credentials, and findings that only affect intentionally insecure local-dev defaults (for example bootstrap `admin`/`admin` when `ENVIRONMENT` is not production-like).

## Safe local defaults

Never commit `.env`, encryption keys, service-account JSON, or database dumps. See [`.env.example`](.env.example) and [`docs/ops/SECRETS_ROTATION.md`](docs/ops/SECRETS_ROTATION.md).
