# Product Requirements Document (PRD): Subscription Billing & Proration Engine

| **Metadata** | **Details** |
| --- | --- |
| **Project Name** | LedgerBill Subscriptions |
| **Document Status** | DRAFT v0.9 |
| **Owner** | Product — Fintech Platform |
| **Finance / Accounting** | RevRec alignment, ASC 606 |
| **Target Release** | Q3 FY26 |

---

## 1. Executive Summary

Our product line is moving from **simple monthly invoices** to **multi-product subscriptions** with **usage meters**, **coupons**, **tax**, and **mid-cycle plan changes**. Finance requires **deterministic rounding**, **immutable invoices**, and **clear audit trails**. This PRD defines a **Subscription Billing & Proration Engine** that calculates **what to charge**, **when**, and **how** credits/debits propagate when users upgrade, downgrade, add seats, or change billing cadence — with **idempotent APIs** and **replay-safe** event processing.

---

## 2. Problem Statement

**Pain today**

- Proration is implemented **ad hoc** in three services → **penny drift** between app, invoice PDF, and GL export.
- **Coupons** interact poorly with trials — customers see unexpected charges on day 8.
- **Usage-based** add-ons are billed in arrears but **quota enforcement** is in a different service → anger when overage bills arrive without prior visibility.

**Desired state**

- Single **billing brain** exposing **preview** and **commit** flows.
- **Rounding policy** documented and tested with **golden vectors**.
- **Usage** and **entitlement** share a **consistent period window**.

---

## 3. Goals & Non-Goals

### Goals

| ID | Goal | Success metric |
| --- | --- | --- |
| G1 | Deterministic pricing | **0** unexplained cent diffs in reconciliation suite |
| G2 | Transparent previews | 100% of plan changes show **itemized** proration before confirm |
| G3 | Finance-ready exports | GL-ready CSV + API within **T+24h** |
| G4 | Operational safety | Idempotent APIs; duplicate webhooks cannot double-bill |

### Non-Goals

- Full **general ledger** — we export to NetSuite (or equivalent); we are not the system of record for GL.
- **Payroll** or **marketplace seller payouts**.
- **Crypto** settlement.

---

## 4. Definitions

| Term | Definition |
| --- | --- |
| **Subscription** | Contract for one customer account with one or more **items** (plan, seats, add-ons). |
| **Billing anchor** | Calendar day (1st) or signup anniversary depending on product setting. |
| **Phase** | Time-bounded segment with a price book (e.g., trial → standard). |
| **Proration** | Time-weighted allocation of prepaid amounts on change. |
| **Credit note** | Negative invoice line reversing all or part of a charge. |

---

## 5. Personas

| Persona | Needs |
| --- | --- |
| **Self-serve customer** | Predictable bills; instant receipts; clear proration explanation |
| **Sales-assisted** | Custom quotes, net-30, PO numbers |
| **Finance** | Closed periods, deferred revenue, dispute handling |
| **Engineering** | Stable APIs, webhooks, sandbox parity |

---

## 6. Core Flows (Detailed)

### 6.1 Upgrade mid-cycle (prepaid monthly)

1. User on **Pro $100/mo** with period **Mar 1 – Mar 31** upgrades to **Business $200/mo** on **Mar 10**.
2. System computes **unused Pro** value: `(21/31) * $100` → per rounding policy.
3. Computes **new Business** for remainder: `(21/31) * $200`.
4. **Immediate charge** = new remainder − unused credit (floor at $0 unless policy allows negative for refunds).
5. New subscription phase starts **Mar 10** with next renewal **Apr 10** *or* aligned to anchor per config.

### 6.2 Downgrade with refund policy

1. If policy allows **service credit** instead of cash refund, issue **non-cash credit balance** with expiry.
2. If cash refund, integrate **refunds pipeline** with risk checks.

### 6.3 Usage-based overage

1. **Meter** aggregates usage hourly; at period end, invoice **min(commit, usage)** per rate card.
2. **Mid-cycle true-up** optional for high-trust enterprise (feature flag).

---

## 7. Functional Requirements

### 7.1 Catalog & pricing

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| CAT-01 | **Price books** versioned; effective dating | P0 | Cannot delete in-use; deprecate only |
| CAT-02 | **Tax codes** mapped per SKU per region | P0 | |
| CAT-03 | **FX** for non-USD: daily rate source + rounding | P1 | Document source |

### 7.2 Subscription lifecycle

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| SUB-01 | Create, amend, cancel, pause | P0 | State machine tested |
| SUB-02 | **Trials** with conversion rules | P0 | No surprise charge without explicit consent text |
| SUB-03 | **Coupons**: percent, fixed, trial extension, seat-specific | P1 | Stacking rules explicit |

### 7.3 Proration & invoicing

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| PROR-01 | Configurable strategies: **time-based daily**, **none**, **full charge next cycle** | P0 | |
| PROR-02 | **Preview** endpoint returns line-level breakdown | P0 | Matches commit within 1 cent |
| PROR-03 | **Immutable invoice** after issuance; corrections via credit notes | P0 | |
| PROR-04 | PDF + email receipt | P1 | Branded template |

### 7.4 Payments & dunning

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| PAY-01 | PSP integration (Stripe-like) with **idempotency keys** | P0 | |
| PAY-02 | **Retry schedule** configurable | P0 | |
| PAY-03 | **Chargeback** webhook creates case | P1 | |

### 7.5 Entitlements

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| ENT-01 | Emit **entitlement snapshot** events on successful payment | P0 | Downstream consumers |
| ENT-02 | Grace period when payment fails | P1 | Feature flags |

---

## 8. Non-Functional Requirements

| Area | Target |
| --- | --- |
| **Correctness** | Property tests + **10k golden cases** from spreadsheet |
| **Latency** | Preview p95 <400ms |
| **Throughput** | 500 invoices/min sustained |
| **Audit** | Every mutation stored with before/after JSON diff |
| **DR** | Multi-AZ; RPO ≤5min |

---

## 9. Reporting & Compliance

- **ASC 606:** separate performance obligations if multiple products bundled — **Finance sign-off** on bundle SKUs.
- **Sales tax / VAT:** AvaTax or equivalent; **nexus** table maintained by tax team.

---

## 10. Metrics

| KPI | Target |
| --- | --- |
| Invoice dispute rate | <0.5% of invoices |
| Dunning recovery rate | Baseline +10% after smarter retries |
| Preview-to-commit conversion | Track funnel |
| Reconciliation breaks | **0** daily |

---

## 11. Risks

| Risk | Mitigation |
| --- | --- |
| Rounding disputes | Publish **rounding policy**; customer support macro |
| PSP outage | Queue charges; clear messaging |
| Catalog errors | Staging dry-run; approval workflow for price changes |

---

## 12. Rollout

1. Internal products only.
2. Shadow parallel run vs. legacy for 30 days.
3. Cutover per tenant with rollback plan.

---

## 13. Open Questions

1. **Annual plans** with monthly true-up — needed at launch?
2. **Seat sync** from IdP — source of truth?
3. **Multi-invoice** per account for subsidiaries?

---

## 14. Appendix — Rounding Policy (Example)

- Currency **USD**: half-up to **cent** at line level; **invoice total** = sum of rounded lines (document choice).
- **Pro-rated days**: use **30/365** method vs. **actual days in month** — **product decision**; must be one global rule per SKU family.

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Product | Initial detailed draft |
