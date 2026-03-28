# Technical Design Document (TDD): Multi-Region Active-Active API Gateway

| **Metadata** | **Details** |
| --- | --- |
| **System** | EdgeMesh API Gateway |
| **Status** | DRAFT v0.9 |
| **Authors** | Edge & Platform Networking |
| **Reviewers** | Security, SRE, Compliance |
| **Last updated** | 2026-03-27 |

---

## 1. Overview

We need to serve **public HTTPS APIs** with **high availability**, **low latency** globally, and **clear failure domains** while maintaining **consistent authentication**, **rate limits**, and **WAF** rules. This document describes a **multi-region active-active** API gateway tier sitting in front of **regional Kubernetes** clusters, using **Anycast + GeoDNS**, **JWT validation at the edge**, **token bucket** rate limiting with **eventually consistent** sync, and **zero-downtime** config rollout.

---

## 2. Requirements

### Functional

| ID | Requirement |
| --- | --- |
| F1 | Terminate TLS 1.2+; support **mTLS** to origin optional |
| F2 | **JWT** validation (OIDC JWKS cache, key rotation) |
| F3 | **Per-tenant** rate limits + global default |
| F4 | **WAF** with OWASP CRS baseline + custom rules |
| F5 | **Request routing** by path to **regional** services; **A/B** and **canary** |

### Non-functional

| ID | Target |
| --- | --- |
| N1 | **p99** edge latency add-on **<10ms** (excluding origin) |
| N2 | **99.995%** monthly availability for auth path |
| N3 | **RPO 0** for configuration **intent** (eventual convergence ≤60s) |
| N4 | **No single region** may take down global control plane |

---

## 3. Architecture

### 3.1 Traffic flow

1. User resolves `api.example.com` → **Anycast** VIP nearest POP.
2. **Edge node** (Envoy or NGINX+Lua) performs TLS, WAF, JWT, rate limit.
3. **Routing** plugin selects **region** based on:
   - **Geo affinity** (cookie/header),
   - **health** of regional origins,
   - **capacity** weights.
4. **Origin** is regional **ingress**; **Idempotency** enforced at app layer.

### 3.2 Control plane

- **Global API** publishes **config bundles** (versioned) to **regional** controllers.
- Each region stores **last-known-good** bundle; **never** fails closed on control plane loss beyond cached TTL.

---

## 4. Authentication

### 4.1 JWT validation

- **Algorithms:** RS256 only in prod.
- **JWKS** fetched every **15 min** + on **kid miss**; negative cache for bad keys **5 min**.
- **Claims required:** `iss`, `aud`, `exp`, `sub`, `tenant_id` (custom).
- **Clock skew:** **120s** leeway.

### 4.2 API keys (legacy)

- **HMAC** signature in header `X-Signature` with **timestamp** anti-replay **5 min** window.
- Deprecation banner in docs; sunset date.

---

## 5. Rate Limiting

### 5.1 Algorithm

- **Token bucket** per **key** = `tenant_id` + **optional** `client_id`.
- **Burst** = 2× sustained RPS unless enterprise contract.

### 5.2 Distributed state

- Each edge maintains **local** bucket + **async** sync via **gossip**-light protocol (Redis Cluster per region + **cross-region** async merge).
- **Overcounting** acceptable briefly; **undercounting** avoided by **floor** sync — document **soft limit** behavior.

### 5.3 Response

- **429** with `Retry-After` (seconds) + `X-RateLimit-*` headers.

---

## 6. WAF & Bot Defense

- **CRS** baseline; **paranoia level** 2 in prod after tuning.
- **Geo block** list for sanctioned regions (compliance).
- **Bot scoring** optional integration (vendor); **challenge** only on `/public` heavy paths.

---

## 7. Routing & Failover

### 7.1 Health checks

- **Synthetic** probes every **5s** from regional **synthetic** runners to **regional** APIs.
- **Automatic** drain if error rate >20% / 3 min or p99 origin >2s.

### 7.2 Sticky sessions

- **Avoid** where possible; when required, **encrypted cookie** `rm=region=us-west`.

---

## 8. Observability

- **Access logs** → **Kafka** → SIEM; **PII scrubbed** at source (query params dropped).
- **Metrics:** RPS, 4xx/5xx, JWT validation failures, WAF blocks, limit hits.
- **Traces:** Edge generates **traceparent** if absent; propagates to origin.

---

## 9. Security Hardening

- **mTLS** gateway ↔ mesh in cluster (SPIFFE IDs).
- **Secrets** via Vault; **short-lived** certs **24h**.
- **DDoS:** upstream provider + **SYN** protections; **challenge** on anomaly.

---

## 10. Config Rollout

1. **Canary** bundle to **5%** nodes in single region.
2. Watch error budget; auto rollback on SLO burn.
3. Promote globally.

---

## 11. DR Scenarios

| Scenario | Behavior |
| --- | --- |
| Region down | Traffic shifts per health; **stateless** edge OK |
| Control plane slow | Use cached bundle; **stale** banner internal only |
| JWKS unavailable | Use cache; if expired >24h, **fail auth** with **503** (documented) |

---

## 12. Testing

- **Load:** 10× peak with **vegeta**; verify limiter stability.
- **Chaos:** partition region; validate failover **<60s**.
- **Security:** OWASP API Top 10 regression suite.

---

## 13. Risks

| Risk | Mitigation |
| --- | --- |
| Split-brain rate limits | Conservative global cap per tenant |
| JWKS outage | Multi-layer cache + status page |
| Rule explosion | Policy-as-code review in CI |

---

## 14. Open Questions

1. **Edge workers** for **lightweight** GraphQL complexity analysis?
2. **EU data residency** — separate **hostname** vs. **same** with routing policy?
3. **WebSocket** long-lived connections — sticky vs. **pub/sub** bridge?

---

## 15. Appendix — Example Rate-Limit Headers

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1711540800
```

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Edge | Initial detailed draft |
