# Technical Design Document (TDD): Secrets Rotation & Vault Integration

| **Metadata** | **Details** |
| --- | --- |
| **System** | KeyBridge / Vault Integration |
| **Status** | DRAFT v0.9 |
| **Authors** | Security Engineering, Platform |
| **Reviewers** | SRE, Compliance, Application Security |
| **Last updated** | 2026-03-27 |

---

## 1. Purpose

Long-lived static secrets in **environment variables** and **Kubernetes secrets** create **blast radius** on compromise and **operational drag** during rotation. This design centralizes **secret lifecycle** in **HashiCorp Vault** (or cloud KMS equivalent) with **automated rotation**, **lease-based credentials**, **auditing**, and **application patterns** that support **dual-key** cutovers without downtime.

---

## 2. Scope

### In scope

- **Database passwords** (Postgres, MySQL), **cache** passwords, **message broker** SASL creds.
- **API keys** for third-party services where **rotation API** exists.
- **TLS certificates** (public + internal) via **ACME** or **PKI** engine.
- **Encryption keys** for **application-level** crypto (DEK wrapping).

### Out of scope

- **End-user** password management.
- **Hardware security modules** (HSM) **procurement** — we assume **cloud KMS** integration for root keys.
- **Third-party** secrets we **cannot** rotate programmatically (manual procedure appendix only).

---

## 3. Threat Model (Summary)

| Threat | Control |
| --- | --- |
| **Secret exfil** from pod | **No** cluster-wide secrets; **only** short-lived tokens |
| **Insider** abuse | **RBAC** in Vault; **dual control** for `prod/*` |
| **Stale cred** after employee exit | **Max TTL** 24h for DB users |
| **Audit gap** | **Immutable** audit log stream to SIEM |

---

## 4. Architecture

```text
                    ┌─────────────────────┐
                    │   Vault Cluster     │
                    │  (HA, auto-unseal)  │
                    └──────────┬──────────┘
                               │
         ┌─────────────────────┼─────────────────────┐
         │ CSI / Agent Inject  │  App Auth (K8s JWT) │
         ▼                     ▼                     ▼
   [ Workloads ]         [ CI Pipelines ]     [ Break-glass ]
```

**Authentication**

- **Kubernetes auth:** service account JWT → Vault role with **namespace** + **service** binding.
- **CI:** **OIDC** federation; **short TTL** tokens.

**Secret delivery**

- **Preferred:** Vault **Agent sidecar** renders **tmpfs** files rotated **automatically**.
- **Alternative:** **CSI driver** mounts **KV v2** secrets; **sync** on rotation event.

---

## 5. Rotation Strategies

### 5.1 Database users (dynamic secrets)

- Vault **Postgres** engine creates **role** `rw_app` with **TTL 24h**.
- App **renews** lease in background; on **failure**, **fetch new cred** and **reconnect** pool with **backoff**.
- **Max connection churn** capped at **10%/min** via jitter.

### 5.2 API keys (static, rotatable)

| Phase | Action |
| --- | --- |
| **T0** | Generate **new** key in vendor UI (automated via API) → store as `v2` in Vault |
| **T1** | Apps read **active key id** from **`/config/active_key`**; support **both** `v1`+`v2` validation during overlap |
| **T2** | Shift traffic validation to **v2** only |
| **T3** | Revoke `v1` |

**Overlap window:** **72h** default; **configurable** per integration.

### 5.3 TLS certificates

- **Public:** **ACME** DNS-01 via Vault PKI plugin or **cert-manager**.
- **Internal mTLS:** Vault **PKI** engine; **24h** certs; **watcher** reloads listeners on **SIGHUP**.

---

## 6. Application Contract

Apps **must**:

1. **Never** log secret values; **redact** known patterns.
2. **Reload** credentials on **`SIGHUP`** or **file watch** on injected paths.
3. **Fail closed** if secret **older than** max staleness **only** when **required** by policy (e.g., signing keys).

**Library shim**

- Provide **language** wrappers: `SecretProvider.getDbCreds()` with **cache** + **metrics**.

---

## 7. Operational Controls

### 7.1 RBAC (Vault)

| Path Pattern | Role | Notes |
| --- | --- | --- |
| `secret/data/{env}/app/{service}/*` | Service identity | Least privilege |
| `secret/data/{env}/shared/*` | Platform admins | Break-glass |
| `pki/*` | Cert operators | Time-bound |

### 7.2 Break-glass

- **Emergency** root seal/unseal procedure **offline**; **annual** drill.
- **One-time** tokens for incident response; **auto-expire** **4h**.

---

## 8. Monitoring & SLOs

| Signal | Alert |
| --- | --- |
| Lease renewal failure rate | Page if **>1%** / 10 min |
| Vault **5xx** | Page |
| **Stale** cert **<48h** to expiry | Warning |
| **SIEM** gap on audit stream | Page |

**SLO:** **99.95%** successful **auth** to Vault monthly.

---

## 9. Disaster Recovery

- **Raft** snapshots every **15 min** to **encrypted** object storage **cross-region**.
- **Restore** runbook: **RTO 4h**, **RPO 15 min** for Vault state.
- **Unseal** keys **Shamir** split **5-of-7** in **physical** safes + **two** cloud KMS wraps.

---

## 10. Compliance Mapping

- **SOC2 CC6.1** — logical access; **CC7.2** — system monitoring.
- **PCI** if in scope — **key rotation** evidence from **Vault audit** + change tickets.

---

## 11. Migration Plan

1. **Inventory** all static secrets (scanner + CMDB).
2. **Shadow:** apps still use K8s secret but **Vault** holds master; nightly **diff** alert.
3. **Dual-read:** app tries Vault first, fallback to K8s (metrics on fallback).
4. **Cutover:** remove fallback; **delete** K8s secret.
5. **Enforce:** CI **blocks** PRs adding **new** static secrets.

---

## 12. Risks

| Risk | Mitigation |
| --- | --- |
| Vault outage | **Cached** creds within TTL; **degraded** mode policy |
| Thundering herd on rotation | **Jittered** renewals |
| Misconfigured PKI | **Lint** certs in CI; **HSTS** checks |

---

## 13. Open Questions

1. **Multi-cloud** — single Vault **cluster** vs. **per-cloud** replication?
2. **Mobile apps** — **no** Vault; use **attestation** + **short** backend tokens only.
3. **Local dev** — **Vault dev** server vs. **cloud** namespace?

---

## 14. Appendix — Example Vault Policy (HCL Illustrative)

```hcl
path "database/creds/pg-app-rw" {
  capabilities = ["read"]
}

path "secret/data/prod/app/payments/*" {
  capabilities = ["read"]
}
```

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Security | Initial detailed draft |
