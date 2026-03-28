# Product Requirements Document (PRD): Identity Verification & KYC Refresh

| **Metadata** | **Details** |
| --- | --- |
| **Project Name** | TrustLine KYC Refresh |
| **Document Status** | DRAFT v0.9 |
| **Owner** | Product — Trust & Safety |
| **Engineering Lead** | TBD |
| **Compliance** | BSA/AML, CIP (Customer Identification Program) |
| **Target Release** | Q3 FY26 |

---

## 1. Executive Summary

Financial institutions must periodically re-verify customer identity when risk signals change, documents expire, or regulatory thresholds are met. Today, operations teams run manual campaigns that are slow, inconsistent, and poorly instrumented. This initiative delivers a **rules-driven KYC refresh program** with in-app flows, document capture, vendor orchestration, and auditable decisioning so we can **reduce manual review volume by 40%** while improving **SLA adherence** for high-risk cohorts.

---

## 2. Problem Statement

**Pain points**

1. **Fragmented triggers:** Risk, fraud, and compliance each maintain separate spreadsheets for “who needs refresh,” causing duplicate outreach and customer fatigue.
2. **Stale vendor logic:** Document verification rules are hard-coded in three services; changing a vendor cutoff requires coordinated deploys.
3. **Weak observability:** We cannot answer “how many customers are blocked pending KYC?” in real time by segment or channel.
4. **Regulatory exposure:** Inconsistent evidence retention windows increase examination findings risk.

**Why now**

- Upcoming partner bank audit explicitly asks for **documented refresh cadence** and **tiered remediation**.
- New vendor supports **liveness + document** in a single API with lower unit cost above 50k monthly verifications.

---

## 3. Goals & Non-Goals

### Goals

| ID | Goal | Measurable outcome |
| --- | --- | --- |
| G1 | Automate eligibility and scheduling of KYC refresh | ≥85% of eligible users receive a structured in-app task without ops ticket |
| G2 | Reduce median time-to-resolution for “docs expired” | From 9 days → **≤72 hours** for digital-only users |
| G3 | Centralize vendor routing | **100%** of verification attempts go through orchestration layer with feature flags |
| G4 | Audit-grade evidence | Every decision exports to the **evidence vault** with immutable hash + retention policy tag |

### Non-Goals

- Full **Customer Due Diligence (CDD)** overhaul for commercial/institutional accounts (separate program).
- Replacing core **CIP at onboarding** — this PRD focuses on **refresh** and **periodic re-validation**.
- Building an in-house **document OCR** model (we integrate vendors only).

---

## 4. Users & Personas

| Persona | Needs | Success criteria |
| --- | --- | --- |
| **Retail customer (US)** | Clear steps, mobile-first, minimal re-entry of known data | Completion rate ≥70% when prompted |
| **Ops analyst** | Queue with explainable reasons, bulk actions, safe overrides | Handle time ↓30% vs. legacy queue |
| **Risk engineer** | Define cohorts, simulate blast radius before go-live | Dry-run report in <10 minutes |
| **Auditor / Legal** | Exportable lineage: trigger → evidence → decision | SOC2 control mapping provided |

---

## 5. User Journeys (Detailed)

### 5.1 Happy path — document expiring soon

1. **Scheduler** identifies passport expiry in **T-45 days** for user tier **T2**.
2. User receives **in-app banner** + optional email (channel prefs respected).
3. User launches **guided capture**: front/back ID, selfie liveness (vendor A).
4. **Orchestrator** routes to vendor A; on `PASS`, status updates to **Verified** with new expiry.
5. **Evidence package** stored; CRM note auto-created with **non-PII** summary.

### 5.2 Exception — vendor timeout

1. Vendor A returns **504** after retries with exponential backoff.
2. Orchestrator fails over to **vendor B** if feature flag `kyc.vendor_fallback=true` and user cohort in allowlist.
3. If all vendors fail, user sees **graceful degradation**: “We’re verifying your documents — try again in 1 hour” + **ops ticket** with correlation ID.

### 5.3 High-risk manual review

1. Vendor returns **REFER** with reason codes `POOR_IMAGE_QUALITY`, `NAME_MISMATCH`.
2. Case enters **manual review queue** with prioritized SLA by risk score.
3. Analyst requests **one additional document** via templated message; user uploads; analyst approves/denies with mandatory note.

---

## 6. Functional Requirements

### 6.1 Policy & eligibility engine

| ID | Requirement | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| POL-01 | Configurable rules for **who** must refresh (tier, product, geography, doc type) | P0 | Rules versioned; draft vs. published; effective date |
| POL-02 | **Quiet hours** and **frequency caps** per channel | P0 | Max 1 outbound prompt / 7 days unless regulatory override |
| POL-03 | **Simulation mode** for risk team | P1 | Dry-run outputs: cohort size, expected vendor cost, blocked users |

### 6.2 Customer experience

| ID | Requirement | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| CX-01 | Responsive web + native SDK hooks for capture | P0 | WCAG 2.1 AA for web flow |
| CX-02 | **Save & resume** within 72 hours | P0 | State machine persisted; no duplicate charges |
| CX-03 | Localization for **en-US**, **es-US** at launch | P1 | All strings in resource files |
| CX-04 | **Accessibility:** screen reader labels for camera steps | P1 | Verified with automated + manual audit |

### 6.3 Vendor orchestration

| ID | Requirement | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| VEN-01 | Pluggable adapters with unified **result schema** | P0 | Mapping table for vendor-specific codes |
| VEN-02 | Idempotency keys on all vendor calls | P0 | Duplicate webhook deliveries do not double-charge |
| VEN-03 | Circuit breaker + per-vendor rate limits | P0 | Alerts when error rate >5% / 15 min |

### 6.4 Operations & admin

| ID | Requirement | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| OPS-01 | Role-based access: analyst vs. supervisor vs. read-only | P0 | Least privilege; SSO groups |
| OPS-02 | **Override** requires dual control for limits >$X | P1 | Four-eyes workflow |
| OPS-03 | Bulk export for partner bank **monthly attestation** | P1 | CSV + checksum; PGP optional |

### 6.5 Data & evidence

| ID | Requirement | Priority | Acceptance criteria |
| --- | --- | --- | --- |
| DAT-01 | PII minimization in logs; **tokenized** user reference in traces | P0 | No raw ID numbers in app logs |
| DAT-02 | Evidence vault write **within 60s** of final decision | P0 | Hash + manifest |
| DAT-03 | Retention tags: **7y** vs. **delete-after-90d** per jurisdiction | P1 | Policy engine assigns tag at ingest |

---

## 7. Non-Functional Requirements

| Category | Requirement |
| --- | --- |
| **Availability** | Orchestration API **99.95%** monthly; degraded mode read-only status page |
| **Latency** | p95 **<800ms** for “start session” excluding vendor |
| **Security** | mTLS to vendors; secrets in vault; quarterly pen test scope includes new surfaces |
| **Privacy** | DPIA updated; **opt-out** of marketing comms does not block regulatory notices |
| **Compliance** | OFAC screening unchanged — still called from existing service; this PRD adds **no new sanctions list source** |

---

## 8. Metrics & Analytics

| Metric | Definition | Target |
| --- | --- | --- |
| Refresh completion rate | Completed / eligible prompts | ≥70% |
| Auto-approval rate | Vendor PASS without manual | Track; not optimized blindly |
| Cost per verification | Vendor $ + internal handling | ≤$0.85 blended at scale |
| Time-to-green | Prompt → Verified median | ≤72h digital |
| Customer contacts | Support tickets / 1k prompts | ≤8 |

**Leading indicators:** vendor latency, capture abandonment step, SDK crash rate.

---

## 9. Dependencies & Risks

**Dependencies**

- Identity graph service for **canonical person ID**
- Feature flag service
- Evidence vault (S3 + manifest service)
- Notification platform for email/push

**Risks**

| Risk | Mitigation |
| --- | --- |
| Vendor outage during peak | Multi-vendor routing + cached “last known good” grace period policy (legal sign-off) |
| False positives spike | Shadow mode 2 weeks; kill switch by cohort |
| Regulatory interpretation drift | Compliance sign-off on rule changes; audit log on every publish |

---

## 10. Rollout Plan

1. **Dark launch:** orchestration behind flag; synthetic traffic in staging.
2. **Pilot:** 1% **T3 low-risk** users, single state.
3. **Expand:** tier-by-tier; enable fallback vendor.
4. **Full:** all retail; deprecate legacy campaign tool.

---

## 11. Open Questions

1. Do we require **paper fallback** for users without smartphones in any jurisdiction?
2. Should **joint accounts** trigger refresh for **all** parties or primary only?
3. Partner bank SLA for **manual review** turnaround — align queue priorities?

---

## 12. Appendix — Example Rule DSL (Illustrative)

```text
RULE kyc_refresh_passport_expiry
WHEN document.type == PASSPORT
 AND document.expiry_date WITHIN 45 DAYS
 AND user.tier IN ["T2", "T3"]
 AND user.region == "US"
THEN CREATE_TASK "kyc_refresh_capture"
WITH priority = RISK_SCORE * 10
```

---

## 13. Document History

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Product | Initial detailed draft |
