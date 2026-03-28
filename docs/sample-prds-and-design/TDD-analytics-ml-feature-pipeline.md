# Technical Design Document (TDD): Data Pipeline for Analytics & ML Features

| **Metadata** | **Details** |
| --- | --- |
| **System** | FeatureLake (Batch + Near-Real-Time) |
| **Status** | DRAFT v0.9 |
| **Authors** | Data Platform, ML Engineering |
| **Reviewers** | Security, Privacy, Finance |
| **Last updated** | 2026-03-27 |

---

## 1. Summary

Machine learning models and **product analytics** require **consistent**, **fresh**, and **well-documented** features derived from **clickstream**, **transactions**, **support tickets**, and **third-party** enrichments. This design defines a **unified feature pipeline**: **ingestion**, **validation**, **transformation**, **entity resolution**, **offline stores** for training, and **online serving** with **point-in-time correctness** to prevent **label leakage**.

---

## 2. Goals

| ID | Goal |
| --- | --- |
| G1 | **Single** feature catalog with **owners**, **SLAs**, and **PII classification** |
| G2 | **Batch** daily features + **streaming** **≤15 min** lag for **selected** signals |
| G3 | **Reproducible** training snapshots with **git SHA** of transforms |
| G4 | **RBAC** on feature sets; **no** raw PII in **feature store** without approval |

---

## 3. Non-Goals

- **Real-time** model **inference** framework selection (assumed **existing** serving layer).
- **Data science** experimentation notebooks — we provide **tables** and **SDK**.
- **Full** **CDC** from every DB on day one — **phased**.

---

## 4. High-Level Architecture

```text
 [ Apps / Services ]
        │ events (Avro/Proto)
        ▼
   [ Kafka / PubSub ]
        │
        ├──────────────► [ Stream Processing (Flink) ] ──► [ Online Feature Store ]
        │                           │
        │                           └──► [ Silver Tables (Iceberg) ]
        │
        └──────────────► [ Batch Ingest (Spark) ] ─────────► [ Gold Feature Sets ]
```

**Medallion layers**

- **Bronze:** raw events, append-only, **schema enforced**.
- **Silver:** cleaned, **PII tokenized**, **deduped**.
- **Gold:** **entity-centric** features (`user_id`, `account_id`, `device_id`).

---

## 5. Entity Resolution

### 5.1 Identifiers

| ID Type | Resolution order |
| --- | --- |
| `user_id` | Canonical from **identity service** |
| `anonymous_id` | **Stitched** to `user_id` on **login** event within **7d** window |
| `device_id` | Vendor SDK + **first-party** cookie hash |

### 5.2 Graph

- **Daily** **connected components** job merges IDs with **confidence** score.
- **Ambiguous** merges → **human** review queue (low volume).

---

## 6. Point-in-Time (PIT) Correctness

**Problem:** Training must not use **future** information.

**Approach**

- All features carry **`as_of` timestamp** and **`event_time`**.
- Training exporter joins labels with features using **`as_of <= label_time`** **per** feature **version** table.
- **Unit tests** on known synthetic timelines.

---

## 7. Feature Definitions

Stored in **Git** as **dbt** / **SQL** / **Python** transforms with:

| Field | Description |
| --- | --- |
| `name` | `f_user_7d_login_count` |
| `owner` | Team + Slack channel |
| `freshness_slo` | e.g., **daily 06:00 UTC** |
| `pii_level` | `none`, `indirect`, `direct` |
| `backfill` | Supported **yes/no** |

**Registry API** exposes **JSON** for **model** **metadata** systems.

---

## 8. Storage

| Store | Use case | Tech |
| --- | --- | --- |
| **Data lake** | Training, audit | S3 + Iceberg |
| **Warehouse** | Analytics SQL | Snowflake/BigQuery |
| **Online** | Low-latency inference | Redis / Dynamo + **bulk** load from batch |
| **Vector** | Embeddings (separate) | Pinecone — **not** in this doc’s scope |

**Online/offline skew** monitoring: **compare** distributions **daily**; alert on **PSI >0.25**.

---

## 9. Streaming Features (Detailed)

**Example:** `s_user_session_duration_ms_1h`

1. **Source:** `page_view` events with **`session_id`**.
2. **Flink** **session windows** **1h**, keyed by `user_id`.
3. **Emit** aggregate to **Kafka** topic `features.streaming.v1`.
4. **Sink** worker upserts **Redis** hash **`u:{user_id}`** field **`sess_dur_1h`** with **TTL 2h**.

**Late data:** **allowed lateness** **10 min**; **side output** to **dead-letter** for manual replay.

---

## 10. Batch Features (Detailed)

**Example:** `f_user_30d_spend_usd`

1. **Nightly** Spark job reads **Silver** `transactions`.
2. **Aggregates** **rolling 30d** per `user_id` **partitioned** by **day**.
3. Writes **partition** `ds=YYYY-MM-DD` in **Gold** table.
4. **Export** to **offline** training manifest with **manifest.json** listing **paths**.

---

## 11. Data Quality

| Check | Tool |
| --- | --- |
| **Schema** drift | **Great Expectations** in CI |
| **Null rate** spikes | **Deequ** in pipeline |
| **Row counts** vs. **upstream** | SQL **reconciliation** |
| **PII** detection | **Macie** / **custom** regex on **Bronze** only |

**SLA:** **blocking** deploy if **critical** checks fail.

---

## 12. Security & Governance

- **Column-level** **masking** in warehouse.
- **Row-level** **filters** by `tenant_id` for **multi-tenant** data.
- **KMS** per environment; **separate** **keys** for **PII** columns.
- **Access** via **IAM** + **ABAC** **tags** on datasets.

---

## 13. Lineage & Compliance

- **OpenLineage** events emitted per job run.
- **Retention:** **Bronze 90d**, **Silver 400d**, **Gold** per **legal** **schedule**.
- **Right to erasure:** **purge** **keys** in **registry**; **rebuild** **derived** tables **async** (documented **latency**).

---

## 14. Performance & Cost

- **Partition** Iceberg by **`ds`** + **`tenant_id`**.
- **Z-order** **high-cardinality** **query** filters where supported.
- **Spot** instances for batch; **autoscale** streaming **on lag**.

---

## 15. Migration

1. **Catalog** existing **ad hoc** Hive tables.
2. **Port** **top 20** features to **dbt** with **tests**.
3. **Deprecate** legacy paths after **consumer** migration.

---

## 16. Risks

| Risk | Mitigation |
| --- | --- |
| Training-serving skew | **Automated** distribution checks |
| **Org** **politics** on **ownership** | **Executive** **sponsor** + **SLO** **dashboards** |
| **Streaming** **bugs** | **Shadow** **write** **parallel** to **batch** **2 weeks** |

---

## 17. Open Questions

1. **Unified** **feature** **SDK** in **Go** + **Python** timeline?
2. **Real-time** **label** **generation** for **fraud** — **separate** **topic**?
3. **Cross-region** **replication** of **online** **store** — **conflict** **resolution**?

---

## 18. Appendix — Example Gold Table Schema (Illustrative)

| Column | Type | Description |
| --- | --- | --- |
| `user_id` | STRING | Canonical |
| `ds` | DATE | Feature **snapshot** date |
| `f_spend_30d_usd` | DECIMAL(12,2) | Rolling sum |
| `f_login_7d_cnt` | INT | Count |
| `_feature_version` | STRING | Git SHA |

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Data Platform | Initial detailed draft |
