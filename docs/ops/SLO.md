# Service level objectives (prod-ready v1)

Owner: engineering  
Last updated: 2026-09-29

## Availability

| Target | Window | Notes |
|--------|--------|-------|
| 99.5% monthly | Calendar month | Measured on `/health/ready` success from the load balancer / uptime check |
| Error budget | ~3.6 h / month | Burn alerts: 2% budget in 1h (page), 5% in 6h (ticket) |

## Latency budgets (API, p95)

| Endpoint class | p95 budget |
|----------------|------------|
| Auth (`/api/auth/login`, `/me`) | ≤ 500 ms |
| Read APIs (list analyses, settings) | ≤ 1 s |
| Analysis start (enqueue ack) | ≤ 2 s |
| Analysis completion (async) | Best-effort; not in request SLO |
| Chat turn | ≤ 30 s (upstream LLM bound) |

## Error rate

- 5xx rate &lt; 1% of requests over 15-minute windows (exclude deliberate 4xx).
- Auth failures expected under attack; alert on sudden spike of `auth.login_failed` audit volume.

## Dependencies

| Dependency | Failure mode | User impact |
|------------|--------------|-------------|
| Postgres | Ready probe fails | Full outage |
| Redis | Degraded in `/health/ready` | Rate-limit / refresh tokens degraded; core API continues unless `ENABLE_REFRESH_TOKENS=true` (then startup fails closed) |
| Pinecone / LLM | Feature errors | Analysis/chat fail; other routes OK |

## Background work

- Analyses stuck in `pending`/`processing` beyond **20 minutes** are failed by periodic cleanup (every 5 minutes). Treat prolonged elevated “failed (timeout)” counts as a signal to check workers, LLM latency, and `GUNICORN_TIMEOUT`.

## On-call

- Primary: engineering on-call rotation (pager for burn alerts + ready probe down &gt; 5 min).
- Escalation: secondary engineer; then product owner for customer comms.
- Runbooks: [PRODUCTION_DEPLOYMENT.md](./PRODUCTION_DEPLOYMENT.md), [BACKUP_RESTORE.md](./BACKUP_RESTORE.md), [HARDENING_PASS_SUMMARY.md](./HARDENING_PASS_SUMMARY.md).

## Review cadence

Revisit SLOs after the first 30 days of production traffic or after any major architecture change.
