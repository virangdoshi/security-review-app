# Product Requirements Document (PRD): Patient Consent & Revocation Platform

| **Metadata** | **Details** |
| --- | --- |
| **Project Name** | Consent Compass |
| **Document Status** | DRAFT v0.9 |
| **Owner** | Product — Clinical & Privacy |
| **Clinical Safety** | Required review for treatment-related consents |
| **Regulatory** | HIPAA, 42 CFR Part 2 (where applicable), state privacy laws |
| **Target Release** | Q4 FY26 |

---

## 1. Executive Summary

Patients must be able to **grant**, **review**, and **revoke** consents for uses of their health data (treatment, payment, operations, research, marketing, and **optional** third-party sharing). Today, consents live in multiple systems (EHR, CRM, data warehouse flags) without a **single source of truth** or a patient-centered UX. This PRD defines a **Consent & Revocation Platform** that provides **versioned policies**, **granular scopes**, **immutable audit trails**, and **near-real-time propagation** to downstream consumers.

---

## 2. Problem Statement

**Current state**

- **Inconsistent copies:** Marketing may believe a user opted in when research flag is false in the warehouse.
- **Slow revocation:** Revocation requests require tickets and can take **days**, violating user expectations and some state laws.
- **Weak provenance:** We cannot reliably show **what text** the user saw at time of consent on **which device**.

**Desired state**

- One **policy catalog** with human-readable summaries + full legal text.
- **Event-sourced** consent ledger with cryptographic integrity checks (hash chain optional in v2).
- **SLA:** Revocation effective for **new** processing within **≤15 minutes** for internal systems; partner SLAs documented separately.

---

## 3. Goals & Non-Goals

### Goals

| ID | Goal | Success metric |
| --- | --- | --- |
| G1 | Unified consent store | **100%** net-new flows write to platform by launch+90d |
| G2 | Patient self-service | ≥80% of revocations without support contact |
| G3 | Explainability | User can download **Consent Receipt** (JSON+PDF) |
| G4 | Operational safety | Zero **unintended** care delivery interruptions from consent changes |

### Non-Goals

- Replacing **Informed Consent for clinical procedures** managed inside the EHR procedure module (integration only).
- **International** data transfers legal framework (GDPR export) — separate initiative; we design **hooks** only.
- Building a full **Legal CMS** — we integrate with existing doc repository.

---

## 4. Personas

| Persona | Description | Primary needs |
| --- | --- | --- |
| **Patient** | Adult consumer using mobile app | Clarity, speed, trust, accessibility |
| **Care coordinator** | Helps patients who struggle with tech | Proxy flows, printable summaries |
| **Privacy officer** | Oversees policy changes | Versioning, impact analysis, reporting |
| **Data engineer** | Consumes consent for pipelines | Reliable streams/APIs, clear semantics |
| **Security** | Threat modeling | Tamper evidence, access controls |

---

## 5. Consent Types & Scopes (Canonical Model)

### 5.1 Consent categories (v1)

| Category | Description | Default at onboarding | Revocable? |
| --- | --- | --- | --- |
| **TPO** | Treatment, Payment, Operations as permitted by HIPAA | Implicit / bundled per notice | Limited — ops uses legal review path |
| **Marketing** | Promotional communications | Opt-in | Yes |
| **Research** | De-identified or limited datasets per protocol | Opt-in | Yes, with protocol-specific caveats surfaced in UI |
| **Third-party API** | Named partner categories (e.g., lab network) | Opt-in per partner class | Yes |
| **Sensitive categories** | Mental health, reproductive, substance use (Part 2) | Extra friction + explicit | Yes where law permits |

### 5.2 Scope dimensions

- **Data categories:** labs, meds, diagnoses, demographics, device telemetry (if collected).
- **Purpose:** care coordination, analytics, product improvement, ads.
- **Retention hint:** display-only; actual retention enforced in downstream systems via **policy tags**.

---

## 6. Detailed User Flows

### 6.1 Grant consent (first time)

1. User opens **Consent Center** from settings.
2. System loads **effective policy bundle** for user’s **jurisdiction** + **product surface**.
3. User expands each section; mandatory acknowledgments for TPO notice.
4. On submit: server validates **policy version IDs** still current; if stale, refresh copy.
5. Server writes **ConsentRecorded** event with: user ID, device, IP region (not raw IP), policy hashes, channel.
6. User receives **confirmation** + optional email receipt.

### 6.2 Partial revoke

1. User disables **Research** but leaves **Marketing** enabled.
2. System evaluates **dependencies** (e.g., research stipend program) → show impact modal.
3. On confirm: emit **ConsentRevoked** with granular scopes.
4. **Downstream projection** services consume event and update flags within SLA.

### 6.3 Emergency / clinical safety

If user attempts to revoke scopes that would **interrupt active treatment workflows** (e.g., data sharing with current care team), show **clinical guardrail** message and route to **phone support** — configurable per org policy.

---

## 7. Functional Requirements

### 7.1 Policy management

| ID | Requirement | Priority | Notes |
| --- | --- | --- | --- |
| POL-01 | Versioned policies with **effective windows** | P0 | No silent retroactive changes |
| POL-02 | Diff view between versions for internal users | P1 | |
| POL-03 | **Jurisdiction matrix** (state/country) maps to policy bundle | P0 | Feature flag per region |

### 7.2 APIs & events

| ID | Requirement | Priority | Notes |
| --- | --- | --- | --- |
| API-01 | REST: record, query current, history | P0 | Idempotent `Idempotency-Key` header |
| API-02 | Event stream (**Kafka**) with schema registry | P0 | Topics: `consent.events.v1` |
| API-03 | **Webhook** subscriptions for partners (HMAC signed) | P1 | Retry policy + dead letter |

### 7.3 Patient UX

| ID | Requirement | Priority | Notes |
| --- | --- | --- | --- |
| UX-01 | WCAG 2.1 AA | P0 | |
| UX-02 | **Plain language** summaries (8th grade target) | P0 | Legal approval workflow |
| UX-03 | **Download receipt** | P1 | PDF + JSON |
| UX-04 | Language: **en**, **es** at launch | P1 | |

### 7.4 Admin & audit

| ID | Requirement | Priority | Notes |
| --- | --- | --- | --- |
| ADM-01 | Immutable audit log; admin reads are logged | P0 | |
| ADM-02 | Break-glass support read with **justification** | P1 | Dual approval |

---

## 8. Non-Functional Requirements

| Area | Target |
| --- | --- |
| **Write availability** | 99.95% |
| **Read path (Consent Center)** | p95 <500ms |
| **Event propagation** | p95 <15min internal; monitor per consumer |
| **RPO / RTO** | RPO ≤5min; RTO ≤1h for consent service |
| **Data residency** | US-only at launch; metadata tagged for future EU shard |

---

## 9. Security & Privacy

- **Encryption:** TLS 1.2+ in transit; AES-256 at rest for DB and object storage.
- **Access:** ABAC — role + purpose of access; no bulk export without workflow.
- **Integrity:** Optional **Merkle batch** export nightly for compliance archives.
- **Minimization:** Do not store full clinical notes in consent service — only IDs and scope.

---

## 10. Metrics

| KPI | Target |
| --- | --- |
| Self-serve revocation rate | ≥80% |
| Policy version mismatch errors | <0.1% of submissions |
| Support tickets / 1k users | <5 |
| Consumer lag (max per downstream) | <30 min p95 |

---

## 11. Risks & Mitigations

| Risk | Mitigation |
| --- | --- |
| Downstream teams ignore events | Executive mandate + **blocking** CI checks for new pipelines |
| User confusion on TPO | Layered UX; links to **Notice of Privacy Practices** |
| Partner webhook abuse | Allowlist IPs; rotate secrets; rate limits |

---

## 12. Rollout

1. Internal dogfood + synthetic users.
2. Beta: 5% users, monitor error budgets.
3. Full rollout + legacy flag sunset plan (6 months).

---

## 13. Open Questions

1. **Minors / guardianship** — when to show proxy vs. patient?
2. **Research** — do IRB-approved protocols require **irrevocable** segments?
3. **Part 2** — separate UI skin and **stricter** logging?

---

## 14. Appendix — Example Event Payload (Illustrative)

```json
{
  "eventType": "ConsentRecorded",
  "eventVersion": 1,
  "occurredAt": "2026-03-27T12:00:00Z",
  "subject": { "patientId": "pat_***", "tenantId": "t1" },
  "policyBundle": { "id": "pb_2026_03", "hash": "sha256:..." },
  "scopes": {
    "marketing": { "granted": true, "channel": ["email", "push"] },
    "research": { "granted": false }
  },
  "evidence": { "surface": "ios", "appVersion": "3.2.1" }
}
```

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Product | Initial detailed draft |
