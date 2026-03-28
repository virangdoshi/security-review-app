# Product Requirements Document (PRD): Real-Time Fraud Alerts & Case Management

| **Metadata** | **Details** |
| --- | --- |
| **Project Name** | Sentinel Cases |
| **Document Status** | DRAFT v0.9 |
| **Owner** | Product — Fraud & Risk |
| **Stakeholders** | Fraud Ops, Customer Support, Legal, Bank Partners |
| **Target Release** | Q2 FY26 |

---

## 1. Executive Summary

Fraud analysts today work across **scoring engines**, **ticketing**, and **core banking** UIs. Alerts lack **standardized narratives**, **entity linking**, and **SLA timers**. This PRD specifies a **unified case management workspace** fed by **real-time alert streams**, with **playbooks**, **assignment rules**, **audit trails**, and **safe customer communications** templates — aiming to cut **mean time to contain (MTTC)** for high-severity alerts by **35%** while reducing **false-positive-driven customer friction** through better investigation tooling.

---

## 2. Problem Statement

**Today**

- Duplicate alerts for the same **fraud ring** create parallel investigations.
- **Context switching:** analysts copy/paste IDs between systems; error-prone.
- **No single timeline:** device, IP, counterparty, and transaction history are fragmented.
- **Weak feedback loop:** model teams rarely get structured labels on **false positives**.

**Tomorrow**

- **Deduplicated cases** with primary/linked alerts.
- **360° entity view** (customer, device graph subset, payment rails) with role-based masking.
- **Outcome coding** feeds model retraining pipelines weekly.

---

## 3. Goals & Non-Goals

### Goals

| ID | Goal | Metric |
| --- | --- | --- |
| G1 | Unified case lifecycle | 100% of P1 alerts create/update a case |
| G2 | Faster containment | MTTC −35% for account takeover (ATO) scenarios |
| G3 | Quality investigations | 100% of closures require **disposition code** |
| G4 | Compliance readiness | Full audit trail export in **<5 minutes** |

### Non-Goals

- Building a new **ML scoring engine** (consume scores via API).
- **Dispute resolution** for credit/debit chargebacks (link out only).
- **Vendor case tools** replacement for non-fraud teams.

---

## 4. Personas

| Persona | Goals | Constraints |
| --- | --- | --- |
| **L1 analyst** | Triage quickly, follow playbooks | Limited data access |
| **L2 investigator** | Deep dive, request more data | Time-boxed SLAs |
| **Team lead** | Queue health, coaching | Read all, approve overrides |
| **Model governance** | Labels, feature requests | No PII export to notebooks without process |

---

## 5. Core Concepts

### 5.1 Alert → Case mapping

- **Alert:** atomic signal from a detector (rule or model) with score, reason codes, payload.
- **Case:** investigative workspace with **status**, **owner**, **priority**, **entities**, **tasks**.
- **Deduplication key:** configurable per alert family (e.g., `user_id + alert_type + rolling_24h_window`).

### 5.2 Severity & SLA

| Severity | Example | First response SLA | Containment target |
| --- | --- | --- | --- |
| P1 | ATO confirmed, outbound transfers | 15 min | 60 min |
| P2 | Suspicious login + new device | 2 h | 24 h |
| P3 | Velocity anomaly | 24 h | 72 h |

SLAs are **paused** when waiting on customer verification, with reason logged.

---

## 6. User Journeys

### 6.1 Triage (L1)

1. Analyst opens **queue** filtered by severity + skills.
2. Opens **case**; sees **summary ribbon**: amount at risk, channels affected, last customer contact.
3. Runs **playbook** “ATO triage”: steps for device history, password reset eligibility, card controls.
4. Decisions: **Escalate**, **Request step-up**, **Close as FP**, **Block** (with dual control if over limit).

### 6.2 Investigation (L2)

1. **Graph panel** shows related users/devices (masked per policy).
2. Analyst attaches **notes** (immutable) and **files** (hash-checked).
3. **Collaboration:** @mention another analyst; internal chat optional integration.

### 6.3 Customer contact

1. From approved **templates**, send SMS/email in-app with **pre-approved** text blocks.
2. All sends logged with template version ID.

---

## 7. Functional Requirements

### 7.1 Ingestion & normalization

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| ING-01 | Consume alerts from **Kafka** topic `fraud.alerts.v2` | P0 | Schema registry enforced |
| ING-02 | **Normalize** reason codes to canonical taxonomy | P0 | Mapping table in admin UI |
| ING-03 | Late/out-of-order events | P1 | Watermark + idempotent upsert |

### 7.2 Case management

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| CAS-01 | CRUD cases; state machine **Open → Investigating → Pending Customer → Closed** | P0 | Invalid transitions blocked |
| CAS-02 | **Assignment** rules: round-robin, load-based, skill tags | P0 | |
| CAS-03 | **Tasks** with due dates and checklists | P1 | |
| CAS-04 | **SLA breach** warnings + escalation path | P0 | Page on-call if P1 breached |

### 7.3 Actions (integrations)

| ID | Requirement | Priority | Notes |
| --- | --- | --- | --- |
| ACT-01 | **Account controls:** lock, restrict outbound ACH | P0 | Via core banking API with idempotency |
| ACT-02 | **Step-up auth** challenge | P1 | Push/SMS OTP |
| ACT-03 | **Card controls** | P1 | Freeze/reissue request |
| ACT-04 | All actions return **correlation IDs** stored on case | P0 | |

### 7.4 Reporting & feedback

| ID | Requirement | Priority | Notes |
| --- | --- | --- | --- |
| REP-01 | Disposition codes required on close | P0 | Enum + free text |
| REP-02 | **FP/FN** labels export to data lake | P0 | Nightly + ad hoc |
| REP-03 | Manager dashboards: queue depth, SLA, analyst throughput | P1 | |

---

## 8. Non-Functional Requirements

| Area | Target |
| --- | --- |
| **Case UI latency** | p95 <1s for case open |
| **Alert → case availability** | p95 <10s from ingest |
| **Durability** | No alert loss; DLQ + replay |
| **Audit** | Tamper-evident logs; **WORM** optional for bank partner |
| **Availability** | 99.95% during business hours |

---

## 9. Security & Privacy

- **PII minimization** in UI via dynamic masking (e.g., full SSN never shown).
- **Break-glass** access to sensitive fields with mandatory reason + manager approval.
- **Segregation of duties:** analyst cannot approve their own limit overrides.

---

## 10. Metrics

| KPI | Definition | Target |
| --- | --- | --- |
| MTTC | Alert → containment action timestamp | −35% vs baseline |
| FP rate | FP dispositions / total alerts (detector-specific) | Track; improve quarterly |
| Analyst throughput | Cases closed / analyst / day | +20% |
| Customer insult rate | Good customers blocked / investigations | <0.3% |

---

## 11. Risks

| Risk | Mitigation |
| --- | --- |
| Core banking API instability | Circuit breakers; manual runbook |
| Alert flooding | Adaptive throttling + surge staffing mode |
| Privacy incident | Strict RBAC, logging, regular access reviews |

---

## 12. Rollout

1. Shadow mode: create cases **without** actions wired.
2. Pilot team (10 analysts).
3. Regional rollout; training + kill switch for auto-assignment.

---

## 13. Open Questions

1. **Cross-border** cases — data residency for EU analysts?
2. **Vendor SOC** — do we expose case notes to processor?
3. **Retention** for closed cases — 7y vs. legal hold exceptions?

---

## 14. Appendix — Disposition Codes (Sample)

| Code | Meaning |
| --- | --- |
| `FP_RULE_TUNING` | False positive; rule threshold issue |
| `TP_ACCOUNT_CLOSED` | True positive; account closed |
| `INCONCLUSIVE` | Insufficient data; monitoring continues |

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Product | Initial detailed draft |
