# Technical Design Document (TDD): Event Sourcing for Ledger & Audit Trail

| **Metadata** | **Details** |
| --- | --- |
| **System** | LedgerCore Audit Plane |
| **Status** | DRAFT v0.9 |
| **Authors** | Platform Engineering |
| **Reviewers** | Security, Finance, Data |
| **Last updated** | 2026-03-27 |

---

## 1. Context & Problem

Our financial **ledger** currently uses a **mutable row** model with compensating entries for corrections. While workable, forensic reconstruction after incidents is **expensive**, and **cross-service** disputes (“who decremented balance first?”) lack a **single authoritative timeline**. We propose an **event-sourced** write model for **money movement intents** with **deterministic projections** to read models — improving **auditability**, **replay**, and **regulatory narrative**.

---

## 2. Goals & Non-Goals

### Goals

| ID | Description |
| --- | --- |
| G1 | **Append-only** event log as source of truth for ledger-affecting actions |
| G2 | **Deterministic** reducers: same events + version → same balance |
| G3 | **Replay** for new projections without backfill from opaque DB state |
| G4 | **Tamper evidence** via signed batches (hash chain) |

### Non-Goals

- Replacing the **payment processor**; we consume PSP webhooks as **facts**.
- Real-time **analytics lake** — we emit **derived** facts asynchronously.
- **Blockchain** — not required; hash chain in **our** storage is sufficient for v1.

---

## 3. High-Level Architecture

```text
[ Clients / Services ]
        │ commands (idempotent)
        ▼
[ Command API ] ──► [ Validator + Policy ] ──► [ Event Store (Kafka) ]
        │                                              │
        │                                              │ compacted topic + DLQ
        ▼                                              ▼
[ Projection Workers ] ──────────────────────► [ Read DB (Postgres) ]
        │                                              │
        └──────────────► [ Outbox → Notifications ]    └── APIs (balances, statements)
```

**Principles**

- **Commands** propose work; **events** record facts.
- **Aggregate ID** = `ledger_account_id` + **per-aggregate sequencing**.
- **Optimistic concurrency:** expected version on command.

---

## 4. Event Model

### 4.1 Canonical envelope

| Field | Type | Notes |
| --- | --- | --- |
| `event_id` | UUIDv7 | Globally unique |
| `aggregate_id` | string | Ledger account |
| `aggregate_type` | enum | `LedgerAccount` |
| `schema_version` | int | Bump on breaking change |
| `causation_id` | UUID | Original command |
| `correlation_id` | string | Trace across services |
| `occurred_at` | timestamptz | User-visible time |
| `recorded_at` | timestamptz | Ingestion time |
| `payload` | JSON | Event-specific |

### 4.2 Event types (v1)

| Event | Payload highlights |
| --- | --- |
| `FundsReserved` | `amount`, `currency`, `hold_id`, `expires_at` |
| `FundsCaptured` | `amount`, `capture_id`, links `hold_id` |
| `FundsReleased` | `hold_id`, `reason` |
| `TransferInitiated` | `counterparty`, `rail`, `idempotency_key` |
| `TransferSettled` | `psp_reference`, `fees` |
| `TransferFailed` | `reason_code`, `retryable` |
| `AdjustmentPosted` | `reason`, `approver`, `ticket_id` |
| `ChargebackReceived` | `dispute_id`, `amount` |

---

## 5. Command Handling

### 5.1 Idempotency

- Clients send `Idempotency-Key` header.
- Server stores **mapping** `key → (aggregate_id, first_event_id)` for **24h** minimum (configurable).
- Retries return **same** outcome snapshot.

### 5.2 Validation layers

1. **Schema** validation (JSON Schema / Protobuf).
2. **Invariant** checks: non-negative available balance unless credit facility flag.
3. **Policy** engine: velocity limits, sanctions hold, account status.

### 5.3 Failure modes

- **Transient:** producer error → **retry with backoff**; command remains **pending**.
- **Permanent:** validation failure → **4xx** with structured `error_code`.
- **Poison:** after N failures → **DLQ** + alert; manual replay tool.

---

## 6. Projections

### 6.1 Balance projection

**State per account**

- `available`, `pending`, `held`, `currency`
- `version` (last applied event seq)

**Reducer** applies events in order; **snapshots** every **N=500** events to speed replay.

### 6.2 Statement projection

- **Daily** rollups for **posted** amounts (not pending holds) — separate consumer group.

### 6.3 Exactly-once illusion

- Kafka **at-least-once** delivery; projection uses **`event_id` dedup** table `(event_id PK)`.

---

## 7. Storage

| Store | Role | Notes |
| --- | --- | --- |
| **Kafka** | Event log | Topic `ledger.events.v1`, retention **7 years** (policy), compaction **disabled** for audit (or tiered storage) |
| **Postgres** | Projections + idempotency + dedup | RLS per tenant if multi-tenant |
| **Object storage** | Monthly **hash chain** manifest | Legal export |

---

## 8. Security

- **PII minimization:** events carry **tokens**, not raw PAN.
- **Encryption:** TLS in transit; KMS for DB and Kafka (where supported).
- **Access:** break-glass for event payload view; **dual control**.
- **Integrity:** nightly job batches events → **Merkle root** signed with **HSM** key.

---

## 9. Observability

- **Metrics:** lag per consumer, replay rate, DLQ depth, command error ratio.
- **Tracing:** OpenTelemetry from command → event → projection.
- **Dashboards:** SLO for **projection lag p95 <30s**.

---

## 10. Migration Plan

1. **Dual-write:** existing service writes **both** legacy table and **emit synthetic events** (validated against legacy outcome).
2. **Shadow read:** compare projection vs. legacy for **30 days**; alert on drift.
3. **Cutover:** read path from projection; legacy writes deprecated.
4. **Decommission:** legacy table **archived**; events remain canonical.

---

## 11. Testing Strategy

- **Property tests:** random event sequences obey invariants.
- **Golden replays:** fixed files for regulator demos.
- **Chaos:** kill consumers; verify lag recovery without corruption.

---

## 12. Risks & Mitigations

| Risk | Mitigation |
| --- | --- |
| Topic misconfiguration (short retention) | Infrastructure as code + CI validation |
| Hot partition | Partition by `aggregate_id` hash; scale consumers |
| Schema drift | Registry + compatibility checks in CI |

---

## 13. Open Questions

1. **Global** vs. **per-currency** accounts — separate aggregates?
2. **GDPR erasure** vs. immutable log — **crypto-shredding** approach?
3. **Cross-region** active-active — CRDT vs. single writer per account?

---

## 14. Appendix — Example Event (JSON)

```json
{
  "event_id": "0195f2c8-7b3a-7c00-9f01-000000000001",
  "aggregate_id": "la_01hqxyz",
  "schema_version": 1,
  "type": "FundsCaptured",
  "payload": {
    "hold_id": "h_123",
    "capture_id": "c_456",
    "amount": { "value": "100.00", "currency": "USD" }
  },
  "occurred_at": "2026-03-27T12:00:00Z"
}
```

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Platform | Initial detailed draft |
