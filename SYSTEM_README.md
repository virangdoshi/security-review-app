# Security Design Review Assistant — System Overview

High-level component diagram.

```mermaid
%%{init: {"flowchart": {"nodeSpacing": 12, "rankSpacing": 28}}}%%
flowchart LR
  User["User & Input<br/>Docs · PRDs · Confluence"]
  UI["Web UI<br/>Next.js"]
  BE["Backend<br/>FastAPI"]
  VDB["Vector DB<br/>Pinecone"]
  RDB["Relational DB<br/>PostgreSQL"]
  ModSvc["Moderation / PII Service"]
  IKB["Internal KB"]
  ASVS["OWASP ASVS"]
  Engine["Analysis & RAG Engine"]
  Guard["Moderation / PII Filter"]
  LLM["LLM Service<br/>OpenAI · Anthropic"]
  Out["Outputs<br/>Findings · PDF/DOCX · Jira"]
  User --> UI --> BE
  BE --> VDB
  BE --> RDB
  ModSvc --> RDB
  BE --> Engine
  IKB --> Engine
  ASVS --> Engine
  Engine --> Guard --> LLM
  Engine --> Out
```

**Flow:** User → Web UI → Backend → Analysis & RAG Engine → Outputs. The engine grounds on **Internal KB** and **OWASP ASVS**, and calls the **LLM** through a **Moderation / PII Filter**.

| Component | What it does |
|-----------|--------------|
| **Web UI** | Upload design docs / PRDs, view findings, manage settings |
| **Backend Service** | Ingestion, analysis orchestration, user management |
| **Vector Database** | Chunk storage and embeddings (Pinecone) |
| **Relational Database** | Metadata, users, credentials, final reports |
| **Moderation / PII Service** | Enforces PII filtering on inputs and outputs |
| **Analysis & RAG Engine** | Component extraction, STRIDE threats, OWASP gaps |
| **Internal KB** | Internal policies and standards used for grounding |
| **OWASP ASVS** | External verification standard used as fallback / gap reference |
| **Moderation / PII Filter** | Screens content on the path to/from the LLM |
| **LLM Service** | OpenAI / Anthropic for analysis |
| **Outputs** | Structured findings, PDF/DOCX export, Jira tickets |
