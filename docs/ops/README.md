# Operations

Day-2 runbooks for Compose / VM deploys.

| Guide | Topic |
|-------|--------|
| [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md) | Env, build, verify, TLS, upgrades |
| [ADMIN_BOOTSTRAP.md](ADMIN_BOOTSTRAP.md) | First admin user |
| [BACKUP_RESTORE.md](BACKUP_RESTORE.md) | Postgres dump / restore |
| [SECRETS_ROTATION.md](SECRETS_ROTATION.md) | Rotate keys; git hygiene after leaks |
| [DEPENDENCY_SECURITY.md](DEPENDENCY_SECURITY.md) | Dependency audits |

Health probes: `GET /health/live`, `GET /health/ready` (DB required; 503 when unhealthy). Prometheus `GET /metrics` needs `METRICS_TOKEN` in production-like envs.
