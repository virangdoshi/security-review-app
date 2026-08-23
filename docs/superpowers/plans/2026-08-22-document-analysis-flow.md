# Document → analysis flow cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Consolidate document intake into one Upload / Search KB / Doc link chooser and always auto-start analysis on `/analysis`.

**Architecture:** Keep existing routes. Make `DocumentWorkflow` the sole intake UI on `/documents`; tighten handoff query params; make `AnalysisResults` start-or-poll on mount; trim nav/command palette Upload entry points.

**Tech Stack:** Next.js App Router (frontend), React client components, existing `apiClient` + analysis/documents APIs.

**Spec:** `docs/superpowers/specs/2026-08-22-document-analysis-flow-design.md`

## Global Constraints

- Incremental only — no single-page wizard.
- Always auto-start analysis when a document is ready.
- Entry must expose search KB, upload, and doc link.
- Prefer reuse of existing endpoints (`/api/integrations/...`, `/api/documents/upload`, `/api/analysis/analyze`).

---

### Task 1: Clean `/documents` handoff + single intake panel

**Files:**
- Modify: `frontend/app/documents/page.tsx`
- Modify: `frontend/components/DocumentWorkflow.tsx` (labels + optional recent; hydrate on KB select)
- Test: manual / existing journeys

**Interfaces:**
- Consumes: `DocumentWorkflow` `onDocumentReady(document: Document)`; optional `auto_analysis` on document
- Produces: navigation to `/analysis?documentId=…&analysisId=…` only when ids are real

- [ ] **Step 1:** On `documents/page.tsx`, remove `IntegrationsDocumentSelector` panel. Keep one `DocumentWorkflow` panel. Replace filename-fallback lookup with an inline error if `!document.id`.
- [ ] **Step 2:** Update idle option copy to “Upload”, “Search KB”, “Doc link”. When selecting a KB search result, hydrate full content via `/api/integrations/fetch-document-by-url` (or existing `/api/fetch-document-by-url` alias) when content/URL requires it — same rules as former selector hydrate.
- [ ] **Step 3:** Optional recent: read/write `last5_integrations` localStorage on idle; clicking a recent item hydrates then calls `onDocumentReady`.
- [ ] **Step 4:** Verify handoff passes `analysisId` when `document.auto_analysis?.started && analysis_id`.

---

### Task 2: Auto-start on `/analysis`

**Files:**
- Modify: `frontend/components/AnalysisResults.tsx`
- Modify: `frontend/app/analysis/page.tsx` (`backHref` → `/documents`)

**Interfaces:**
- Consumes: `existingAnalysisId?: string | null`, `document.id`
- Produces: one `POST /api/analysis/analyze` when no existing id; otherwise poll only

- [ ] **Step 1:** Add a mount effect: if no `existingAnalysisId`, call `startAnalysis()` once per `document.id` (guard with ref to avoid double-invoke in Strict Mode where possible).
- [ ] **Step 2:** Remove happy-path “Start analysis” primary button; keep “Try again” on error.
- [ ] **Step 3:** Set analysis page `backHref` to `/documents`.

---

### Task 3: Nav + palette alignment

**Files:**
- Modify: `frontend/components/SidebarNavigation.tsx`
- Modify: `frontend/components/CommandPalette.tsx`
- Modify: `frontend/contexts/NavigationContext.tsx` if upload active-item mapping becomes dead

- [ ] **Step 1:** Remove sidebar Reviews → Upload item.
- [ ] **Step 2:** Point command palette upload action to `/documents?mode=upload`.
- [ ] **Step 3:** Leave `/upload` redirect page in place.

---

### Task 4: Smoke check

- [ ] **Step 1:** Typecheck / lint touched frontend files if project scripts exist.
- [ ] **Step 2:** Confirm no remaining imports of `IntegrationsDocumentSelector` from `documents/page.tsx` (component file may remain unused for now — do not delete unless trivial).
