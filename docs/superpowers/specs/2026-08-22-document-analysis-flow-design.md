# Streamline document fetch → analysis flow

**Date:** 2026-08-22  
**Status:** Approved (approach 1; user confirmed entry + analysis sections; remaining via yolo)

## Goal

One clear path: add a document → analysis auto-starts → land on review results. Incremental cleanup only — keep `/documents` → `/analysis` → `/reviews/[id]`.

## Constraints

- Do not radically restructure pages or build a single-page wizard.
- Analysis always auto-starts once a document is ready (no confirm step).
- Entry must support: **search KB**, **upload**, **paste doc link**.

## Entry (`/documents`)

- Single panel driven by `DocumentWorkflow`:
  1. Upload (PDF/Markdown)
  2. Search KB (integrations/engineering documents)
  3. Doc link (URL fetch)
- No second search or URL UI on the same page (`IntegrationsDocumentSelector` full UI removed from this page).
- Optional: short “Recent” picks (last-used) under the chooser — not a duplicate search.
- Handoff: `router.push(/analysis?documentId=…)` and include `analysisId` when auto-analysis already started.
- If document has no id after add/select: show error on `/documents`; do not guess by filename.

## Analysis (`/analysis`)

- Load document by `documentId`.
- If `analysisId` present: poll that run only.
- If only `documentId`: start analysis once on mount, then poll.
- Happy path: no primary “Start analysis” click; show starting/progress UI.
- On failure: keep “Try again”.
- On completion: keep redirect to `/reviews/[id]`.
- Back: `/documents`.

## Navigation

- Sidebar: keep **New review** → `/documents`.
- Remove standalone **Upload** nav item (redirect-only today).
- Align command palette “Upload” to `/documents?mode=upload`.
- Keep `/upload`, `/search`, `/fetch` redirect splash pages for bookmarks.

## Out of scope

- Step-progress chrome across pages
- Inline analysis on `/documents`
- Backend analysis/pipeline changes (unless a broken endpoint path blocks handoff)
- Redesign of `/reviews/[id]` or indexed documents library

## Testing

- Manual: upload, KB search select, URL fetch each land on analysis and auto-run.
- Unit/component or light frontend test if present patterns allow: AnalysisResults auto-starts without `existingAnalysisId`.
- Existing e2e journeys that hit documents/analysis should still pass.
