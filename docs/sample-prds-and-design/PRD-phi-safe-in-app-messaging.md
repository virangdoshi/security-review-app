# Product Requirements Document (PRD): In-App Messaging & PHI-Safe Notifications

| **Metadata** | **Details** |
| --- | --- |
| **Project Name** | CareThread Messaging |
| **Document Status** | DRAFT v0.9 |
| **Owner** | Product — Patient Experience |
| **Clinical** | Nursing triage alignment |
| **Compliance** | HIPAA minimum necessary, state telehealth rules |
| **Target Release** | Q2 FY26 |

---

## 1. Executive Summary

Patients increasingly expect **asynchronous messaging** with their care teams similar to consumer chat apps. Healthcare imposes **strict boundaries**: not all staff may see **PHI**, messages may constitute **care records**, and **urgent symptoms** must not be lost in a backlog. This PRD defines **secure in-app messaging** with **role-based visibility**, **structured triage**, **SLA-backed responses**, **EHR integration**, and **notification policies** that avoid leaking sensitive content on lock screens.

---

## 2. Problem Statement

**Today**

- **SMS** is used for ad hoc communication → **no audit trail** in the clinical record, **screen leak** risk.
- Email is **slow** and not integrated into workflows.
- Staff use consumer tools (**shadow IT**) when under pressure.

**Tomorrow**

- **Threaded conversations** tied to **encounters** or **care programs**.
- **Routing** to the right pool (pharmacy vs. nurse vs. billing).
- **Smart notifications** that escalate when **red-flag keywords** appear.

---

## 3. Goals & Non-Goals

### Goals

| ID | Goal | Metric |
| --- | --- | --- |
| G1 | Replace non-compliant channels for routine questions | −60% PHI SMS in pilot clinic |
| G2 | Timely response | p90 first staff response **<4 business hours** for non-urgent |
| G3 | Clinical traceability | ≥95% of clinical threads **exported/summarized** to EHR |
| G4 | Patient trust | NPS +5 in messaging beta cohort |

### Non-Goals

- **Live video** (covered elsewhere).
- **AI diagnosis** from free text — only **routing/FAQ bots** with guardrails in scope.
- Full **contact center telephony** replacement.

---

## 4. Personas

| Persona | Description |
| --- | --- |
| **Patient** | Sends questions, reads education snippets, receives reminders |
| **RN triage** | Screens messages, escalates to MD |
| **Physician** | Reviews async updates; may respond briefly |
| **Billing specialist** | Handles cost questions; **no clinical PHI** beyond minimum |
| **Admin** | Configures pools, hours, templates |

---

## 5. Message Classes & Routing

| Class | Examples | Routing | SLA |
| --- | --- | --- | --- |
| **Administrative** | Hours, billing | Non-clinical pool | 24h |
| **Routine clinical** | Med refill timing | Nursing triage | 4h business |
| **Urgent clinical** | Chest pain, suicidal ideation | Immediate escalation + **911/988** guidance | Minutes |

**Triage model:** patient selects **category** at send time; NLP **assist** suggests bump to urgent (human confirms).

---

## 6. Detailed Flows

### 6.1 Patient sends routine message

1. Opens **Messages**; chooses thread or starts new.
2. Selects **topic**; free text + optional attachments (policy-limited file types).
3. **Pre-send check:** if keywords `chest pain`, show **safety interstitial** with emergency instructions; still allow send after acknowledgment.
4. Message stored **encrypted**; staff inbox notified per pool rules.

### 6.2 Staff responds

1. Staff sees **masked** patient header per role.
2. **Templates** for common answers (versioned, approved).
3. **Sign** message with name + role; optional **link** to patient education.

### 6.3 After-hours

1. Auto-reply: **hours + how to get urgent care**.
2. Messages queue; **pager** only for urgent class.

---

## 7. Functional Requirements

### 7.1 Messaging core

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| MSG-01 | End-to-end encrypted storage; keys per tenant policy | P0 | |
| MSG-02 | Threading, read receipts (configurable) | P0 | |
| MSG-03 | Attachment scanning: malware + **DLP** for accidental SSN | P0 | Block or strip |
| MSG-04 | **Edit/delete** policy: patients can edit **before read**; staff edits audited | P1 | |

### 7.2 Notifications

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| NOT-01 | Push title/body **never** contains PHI by default | P0 | “You have a new message” |
| NOT-02 | **Critical** flag for urgent class only | P0 | |
| NOT-03 | Email digest optional; **no PHI** in email body | P0 | Link to app |

### 7.3 Staff workspace

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| STF-01 | Queues + filters + assignment | P0 | |
| STF-02 | Internal **notes** not visible to patient | P0 | Clear UI separation |
| STF-03 | **Macros** with placeholders | P1 | |

### 7.4 EHR & compliance

| ID | Requirement | Priority | Acceptance |
| --- | --- | --- | --- |
| EHR-01 | Generate **continuity of care document** snippet or PDF export | P1 | Partner-specific |
| EHR-02 | **Audit log**: view, send, export events | P0 | |
| EHR-03 | **Retention** per policy; legal hold | P0 | |

---

## 8. Non-Functional Requirements

| Area | Target |
| --- | --- |
| **Delivery latency** | p95 <3s inbox refresh |
| **Availability** | 99.95% |
| **Scale** | 10k concurrent threads / region |
| **Accessibility** | WCAG 2.1 AA |

---

## 9. Safety & Abuse

- **Harassment** reporting for staff; **block** workflow with HR policy.
- **Spam** rate limits per patient.
- **Minor accounts** — guardian visibility rules per state.

---

## 10. Metrics

| KPI | Target |
| --- | --- |
| Median first response | <4h business |
| **Missed escalation** incidents | **0** |
| Patient satisfaction (post-thread survey) | ≥85% “satisfied” |
| Staff time per thread | Baseline −15% with templates |

---

## 11. Risks

| Risk | Mitigation |
| --- | --- |
| Mis-triage | Mandatory categories + NLP assist + QA sampling |
| Notification fatigue | Smart batching |
| EHR export mismatch | Pilot with one EHR depth-first |

---

## 12. Rollout

1. Single specialty clinic pilot.
2. Expand specialties; train staff.
3. National rollout with 24/7 vendor backup for coverage.

---

## 13. Open Questions

1. **Languages** supported for templates vs. free text moderation?
2. **Billing** for message-based visits — CPT coding ownership?
3. **Audio** messages allowed?

---

## 14. Appendix — Sample Safe Push Payloads

| Scenario | Push title | Body |
| --- | --- | --- |
| Default | “New message” | “Open the app to read from your care team.” |
| Urgent | “Time-sensitive message” | “You may need to act soon. Open the app.” |

| Version | Date | Author | Changes |
| --- | --- | --- | --- |
| 0.9 | 2026-03-27 | Product | Initial detailed draft |
