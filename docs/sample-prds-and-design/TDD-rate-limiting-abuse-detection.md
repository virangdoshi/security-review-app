# Technical Design Document (TDD): Rate Limiting & Abuse Detection Service

| **Metadata** | **Details** |
| --- | --- |
| **System** | ShieldWall (Edge Policy Service) |
| **Status** | DRAFT v0.9 |
| **Authors** | Trust & Safety Platform |
| **Reviewers** | Security, SRE, Legal |
| **Last updated** | 2026-03-27 |

---

## 1. Introduction

**Rate limiting** alone stops **casual** abuse but is insufficient against **distributed** attacks and **credential stuffing**. This document specifies a **centralized policy service** combining **token bucket / sliding window** limits, **behavioral signals**, **device reputation**, and **optional CAPTCHA escalation** — with **sub-millisecond** hot-path evaluation at the edge via **local caches** and **async** enrichment.

---

## 2. Objectives

| ID | Objective |
| --- | --- |
| O1 | Protect **login**, **signup**, **password reset**, **OTP verify**, and **high-cost** APIs |
| O2 | **Minimize** friction for legitimate users (**<0.1%** challenge rate global) |
| O3 | Provide **explainable** decisions to **support** (hashed identifiers only) |
| O4 | **Horizontally scale** to **1M RPS** aggregate across regions |

---

## 3. Architecture Overview

```text
 Request ─► [Edge POP] ─► Local Evaluator (Lua/WASM)
                │                 │
                │ cache miss      │ features
                ▼                 ▼
         [ Regional Redis ]   [ Feature Store ]
                │                 │
                └───────┬─────────┘
                        ▼
                 [ Policy Engine ]
                   (async updates)
                        │
                        ▼
                 [ Rules Registry ]
                   (Git-backed, signed)
```

**Hot path:** **Edge** answers **allow / soft-limit / challenge / block** using:

- **Fixed window** counters in **Redis** (sharded).
- **Bloom filter** for **known bad IPs** (optional).
- **Embargo list** for **stolen credential** hash prefixes (k-anonymity API).

**Warm path:** **Fraud models** score events → **update** user/device risk **tier** asynchronously.

---

## 4. Policy Model

### 4.1 Dimensions

Policies are keyed by **`route_template` × `tenant_id` × `risk_tier`**.

| Dimension | Examples |
| --- | --- |
| **Identity** | IP, ASN, user_id, device_fingerprint, email domain |
| **Behavior** | velocity, failed logins, geo jump |
| **Client** | app version, attestation status |

### 4.2 Actions

| Action | HTTP | UX |
| --- | --- | --- |
| `ALLOW` | 200 | Normal |
| `THROTTLE` | 429 | Retry-After |
| `CHALLENGE` | 403 + body | CAPTCHA / WebAuthn step-up |
| `BLOCK` | 403 | Hard block with support code |
| `SHADOW` | 200 | Log only (canary rules) |

---

## 5. Algorithms

### 5.1 Sliding window (approximate)

- Use **Redis** `INCR` with **TTL bucket chaining** or **GCRA** (generic cell rate algorithm) for smoothness.
- **Keys:** `rl:{tenant}:{route}:{dimension_value}` with **dimension** chosen carefully to avoid **hot keys** (salt with hash prefix).

### 5.2 Distributed stuffing detection

- Maintain **rolling** set of **failed** login `(email_norm, ip)` pairs in **probabilistic** structures.
- **Threshold:** **≥10** failures / **15 min** from **≥50** distinct IPs → **ASN-level** mitigation (temporary).

### 5.3 Device fingerprint

- Client sends **non-PII** signals: canvas hash, fonts, **WebAuthn** availability.
- Server computes **fingerprint_v2**; **rotate** salt quarterly.

---

## 6. Data Stores

| Store | Usage | Retention |
| --- | --- | --- |
| **Redis Cluster** | Counters, ephemeral blocks | 7–30 days sliding |
| **DynamoDB / Cassandra** | Longer **device** reputation | 180 days |
| **Kafka** | Raw **security events** | 90 days hot, archive cold |
| **S3** | Forensic exports | 1 year |

**PII:** Email stored **only** as **HMAC** with **tenant-specific** pepper.

---

## 7. Control Plane

- **Rules** authored as **YAML** in Git; **PR** required; **signature** by **two** approvers for `prod`.
- **CI** runs: schema validation, **simulation** against **last 7d** sampled traffic (offline).
- **Deploy** pushes to **config bus**; **edges** pull **versioned** bundles **every 30s**.

---

## 8. Observability

| Metric | Description |
| --- | --- |
| `shield.decisions{action}` | Counter |
| `shield.latency_ms` | Histogram at edge |
| `shield.fp_reports` | User-reported false positives |
| `shield.challenge.solve_rate` | CAPTCHA vendor webhook |

**Alerting:** spike in `BLOCK` without corresponding **attack** telemetry → possible **misconfiguration**.

---

## 9. Privacy & Legal

- **EU** users: **ASN blocks** must respect **proportionality**; document **DPIA**.
- **Retention** minimization: **no** raw IP stored >**90 days** unless **security incident** ticket.
- **Transparency:** public **status** page section “Security protections” high-level only.

---

## 10. Failure Modes

| Scenario | Behavior |
| --- | --- |
| Redis unreachable | **Fail open** for `THROTTLE` with **tight** local token bucket (conservative) — **configurable**; default **fail closed** for `LOGIN` only |
| Model store stale | Degrade to **rule-only** |
| CAPTCHA vendor down | Skip to **email OTP** if policy allows |

**Fail-closed vs open** is **per-route**; **login** defaults **closed**.

---

## 11. Testing

- **Replay** production traffic in **shadow** mode.
- **Game days** for **DDoS** simulation.
- **Bias** review for **geo** rules quarterly.

---

## 12. Rollout

1. **Shadow** all new rules **7 days**.
2. **Canary** `CHALLENGE` on **1%** traffic.
3. **Promote**; **kill switch** per tenant.

---

## 13. Risks

| Risk | Mitigation |
| --- | --- |
| False positives harm revenue | **Tiered** rollout + support **fast-lane** unblock |
| Hot key on viral IP | **Anycast** + **shard** + **aggregate** at ASN |
| Rule complexity | **Lint** + **max depth** |

---

## 14. Open Questions

1. **Shared** Redis vs. **per-tenant** isolation for **noisy neighbor**?
2. **Mobile attestation** — **Play Integrity / DeviceCheck** required for **high-value** actions?
3. **GDPR** right to erasure vs. **fraud** retention — **legal** mapping?

---

## 15. Appendix — Sample Rule Snippet (YAML)

```yaml
route: POST /v1/auth/login
tenant: "*"
when:
  - signal: failed_login_burst
    window: 15m
    threshold: 20
then:
  action: CHALLENGE
  challenge: captcha_v3
  ttl: 30m
```

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Trust & Safety | Initial detailed draft |
