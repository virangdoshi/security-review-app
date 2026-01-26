# Product Requirements Document (PRD): Security Design Review (SDR) Assistant

| **Metadata** | **Details** |
| --- | --- |
| **Project Name** | Project Sentinel (Internal Working Title) |
| **Document Status** | DRAFT v1.0 |
| **Owner** | Product Security Team |
| **Target Audience** | Security Architects, Developers, Engineering Managers |
| **Development Phase** | MVP (Minimum Viable Product) |

---

## 1. Problem Statement & Opportunity

**The Problem:**
Security Design Reviews (SDRs) are a bottleneck. The ratio of Developers to Security Engineers is often 100:1. This leads to:

* **Review Lag:** Developers wait days/weeks for a security review.
* **Shadow IT:** Teams bypass security to ship faster.
* **Inconsistency:** Different security engineers give conflicting advice based on memory rather than documented standards.

**The Opportunity:**
Leverage Large Language Models (LLMs) with Retrieval-Augmented Generation (RAG) to automate the "Tier 1" review process. By ingesting our internal Integrations and external standards (OWASP ASVS), we can provide instant, standardized feedback on Design Docs and PRDs.

---

## 2. Goals & Success Metrics

### **Primary Goals**

1. **Reduce Manual Toil:** Automate 70% of routine checklist verification (e.g., "Is TLS enabled?", "Is AuthZ defined?").
2. **Standardize Policy Enforcement:** Ensure every review references the exact internal Confluence Policy.
3. **Reduce False Positives:** Prioritize internal "Golden Paths" over generic internet security advice.

### **Key Performance Indicators (KPIs)**

* **Recall:** The system identifies >90% of critical design flaws found by human reviewers in a benchmark set.
* **Hallucination Rate:** <5% of citations reference non-existent policies.
* **Time-to-Feedback:** Reduce initial feedback time from 3 days (human queue) to <5 minutes (bot).

---

## 3. User Personas

* **Persona A: The AppSec Engineer (Primary Admin)**
* *Needs:* A tool to "pre-read" documents and highlight risky areas so they can focus on complex logic flaws. Wants to easily update the "brain" when policies change.


* **Persona B: The Product Developer**
* *Needs:* Instant feedback before they write code. Wants clear, actionable instructions (e.g., "Use Library X," not just "Secure your inputs").



---

## 4. Functional Requirements

### **4.1 Knowledge Ingestion (The "Brain")**

| ID | Requirement | Priority | Description |
| --- | --- | --- | --- |
| **ING-01** | Internal Integrations Connectors | **P0** | Must ingest **Confluence** pages (specifically from `SEC` and `ENG` spaces) and **Git** repos (Markdown/RST). |
| **ING-02** | External Standards | **P1** | Must ingest **OWASP ASVS** (JSON format) and map them as a "secondary" authority layer. |
| **ING-03** | Auto-Refresh | **P1** | The vector database must update automatically (via Cron/Webhook) when Confluence pages are modified. |
| **ING-04** | Metadata Tagging | **P0** | Content must be tagged by source type (`internal_mandatory` vs. `external_recommended`) to enable hierarchical logic. |

### **4.2 Input Processing**

| ID | Requirement | Priority | Description |
| --- | --- | --- | --- |
| **INP-01** | Multi-Format Support | **P0** | Support PDF, Markdown, and Google Doc links as input. |
| **INP-02** | Diagram Parsing | **P2** | Ability to interpret text descriptions of architecture or basic image-to-text (multimodal) for diagrams. |
| **INP-03** | PII Redaction | **P0** | Automatically detect and redact sensitive PII/Secrets from the prompt before sending to the LLM provider. |

### **4.3 Analysis Engine (The "Logic")**

| ID | Requirement | Priority | Description |
| --- | --- | --- | --- |
| **ANA-01** | Component Extraction | **P0** | Extract list of assets (DBs, Queues, APIs) and trust boundaries from the input doc. |
| **ANA-02** | Hierarchical Policy | **P0** | Logic Rule: *IF* an Internal Policy exists for a component, enforce it. *ELSE* fallback to OWASP ASVS. |
| **ANA-03** | Threat Modeling | **P1** | Apply STRIDE framework to identified data flows and generate specific threat scenarios. |
| **ANA-04** | Gap Analysis | **P1** | Explicitly list "Missing Information" (e.g., "The doc does not specify how secrets are managed"). |

### **4.4 User Interface & Output**

| ID | Requirement | Priority | Description |
| --- | --- | --- | --- |
| **UI-01** | Chat Interface | **P0** | Simple conversational UI (Chainlit/Streamlit) supporting follow-up questions. |
| **UI-02** | Cited Evidence | **P0** | Every finding must include a hyperlink to the source Confluence page or ASVS section. |
| **UI-03** | Export Artifact | **P1** | "Download Report" button (PDF/Markdown) to attach to Jira tickets. |
| **UI-04** | Feedback Loop | **P1** | "Thumbs Up/Down" on individual findings to log data for model improvement. |

---

## 5. Non-Functional Requirements

* **Security:**
* The application must be deployed inside the corporate VPC.
* AuthN/AuthZ via Corporate SSO (Okta/Entra ID).
* LLM Provider must be Enterprise-grade (Zero Data Retention policy enabled).


* **Latency:** Analysis of a 10-page PRD should take <60 seconds.
* **Reliability:** 99.9% uptime during business hours.

---

## 6. Technical Architecture (High Level)

* **Frontend:** Chainlit (Python)
* **Orchestrator:** LangGraph (Stateful Agent Workflow)
* **Vector DB:** Pinecone (Serverless)
* **Embeddings:** OpenAI `text-embedding-3-small` (or AWS Titan)
* **Inference:** Claude 3.5 Sonnet (via Bedrock/Anthropic)
* **Storage:** Postgres (for chat history and user feedback)

---

## 7. Roadmap & Phasing

### **Phase 1: MVP (Weeks 1-4)**

* **Scope:** Command-line Interface (CLI) or Basic Streamlit UI.
* **Data:** Manual upload of PDF policies (no live Confluence connection).
* **Goal:** Prove that the LLM can accurately find violations in 10 past PRDs.

### **Phase 2: Integration (Weeks 5-8)**

* **Scope:** Full Chainlit UI + SSO.
* **Data:** Live Confluence connector.
* **Goal:** Beta release to the AppSec team for internal dogfooding.

### **Phase 3: Self-Service (Weeks 9+)**

* **Scope:** Slack Bot integration or GitHub PR Bot.
* **Goal:** Release to Developers for "Self-Service" reviews.

---

## 8. Risks & Mitigation

| Risk | Impact | Mitigation Strategy |
| --- | --- | --- |
| **LLM Hallucination** | High (Bot invents a policy) | "Grounding" prompts that forbid answering without retrieving a source. Strict "Citation Required" UI. |
| **Data Staleness** | Medium (Bot references old policy) | Automated daily re-indexing of Confluence spaces. |
| **User Trust** | High (Devs ignore the bot) | Start with the tool as an "Assistant to AppSec" only. Do not expose to devs until accuracy is proven >90%. |