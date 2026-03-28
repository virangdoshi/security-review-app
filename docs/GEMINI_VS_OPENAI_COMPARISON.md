# Gemini vs OpenAI — What’s Going On

## How provider is chosen

- **Default:** `DEFAULT_LLM_PROVIDER` in env (e.g. `openai` or `gemini`).
- **Override:** DB setting `llm_provider` for user `"default"` (Settings → LLM provider). AnalysisService applies this at the start of each analysis.
- **Result:** `llm_service.default_provider` is used for all LLM calls in that run (unless a call forces another provider).

---

## Security analysis (`analyze_security`)

| Aspect | OpenAI | Gemini |
|--------|--------|--------|
| **Entrypoint** | `_analyze_security_with_openai(...)` | `_analyze_security_with_gemini(...)` |
| **Model** | `gpt-5.1` | `models/gemini-3.1-pro-preview` |
| **Input** | Full document `content` + components text + context chunks. Same for both. | Same. |
| **System prompt** | Same long OWASP/ASVS/MITRE prompt. | Same. |
| **User prompt** | `DESIGN DOCUMENT: {content}` + COMPONENTS + TASK. | Same. |
| **API shape** | `messages=[{role: "system", ...}, {role: "user", ...}]`, `response_format={"type": "json_object"}`, `max_completion_tokens=8000`. | `GenerateContentConfig(system_instruction=..., response_mime_type="application/json", max_output_tokens=8000)`, `contents=user_content`. |
| **Execution** | Sync-style `create()` (async client). | Async `aio_client.models.generate_content()`. |
| **Response** | `json.loads(moderated_result)`. | `json.loads` → regex fallback → `json_repair` if needed. |
| **Output shape** | `{ "findings": [...], "document_summary": {...}, "raw_output": "..." }`. | Same. Neither returns `components`. |
| **Finding mapping** | Priority fallback, source_type, citation_url, full recommendation, full metadata. | Same (parity). |

So for **security analysis**, the only real differences are the API (OpenAI vs Gemini), the model name, and Gemini’s extra JSON-parse fallbacks. Input, prompt, and output structure are aligned.

---

## Component extraction (`extract_components`)

| Aspect | OpenAI | Gemini |
|--------|--------|--------|
| **Routed?** | Yes. Used when provider is openai (or not gpt-5-mini). | **No.** There is no `_extract_components_with_gemini`. |
| **What actually runs** | `openai_client.chat.completions.create` with `gpt-4o-mini`, JSON. | When provider is Gemini, code still runs the **OpenAI** branch (same `openai_client` call). |
| **If only Gemini key is set** | N/A. | **Fails:** `openai_client` is None, so component extraction raises. |
| **If both keys set, provider = Gemini** | Not used for this call. | Component extraction still uses **OpenAI** (gpt-4o-mini). |

So **component extraction** is OpenAI-only in practice. With provider = Gemini, the hybrid fallback “extract components when empty” still calls `extract_components_comprehensive` → `extract_components(provider=None)` → default_provider (Gemini), but the implementation has no Gemini branch, so it uses the same OpenAI path and requires an OpenAI key.

---

## Other LLM operations

| Operation | OpenAI | Gemini |
|-----------|--------|--------|
| **analyze_threats** | Has dedicated path. | No Gemini path; uses OpenAI path when provider is Gemini (needs OpenAI key). |
| **analyze_gaps** | Has dedicated path. | No Gemini path; uses OpenAI path (needs OpenAI key). |
| **generate_detailed_risk_analysis** | Used. | No Gemini-specific path; falls back to OpenAI when provider is Gemini. |

So **threats, gaps, and risk analysis** are implemented for OpenAI; for Gemini they rely on the same OpenAI code and keys.

---

## Summary table

| Operation | OpenAI | Gemini |
|-----------|--------|--------|
| **Security analysis** | ✅ Dedicated implementation, full doc, same prompt. | ✅ Dedicated implementation, full doc, same prompt. |
| **Component extraction** | ✅ Implemented and used. | ❌ Not implemented; OpenAI path used (needs OpenAI key). |
| **Threat analysis** | ✅ Implemented. | ❌ Not implemented; OpenAI path used. |
| **Gap analysis** | ✅ Implemented. | ❌ Not implemented; OpenAI path used. |

So: **only security analysis** is truly “Gemini vs OpenAI” with both sides implemented. Everything else (components, threats, gaps) is OpenAI-only; with provider = Gemini they still run the same OpenAI code when both keys exist, and fail if only Gemini is configured.

---

## Flow comparison (default hybrid)

**When provider = OpenAI:**

1. Hybrid runs → `analyze_security(..., provider=openai)` → **OpenAI** (gpt-5.1).
2. Components empty → `extract_components_comprehensive()` → **OpenAI** (gpt-4o-mini).
3. Response has findings + components.

**When provider = Gemini:**

1. Hybrid runs → `analyze_security(..., provider=gemini)` → **Gemini** (gemini-3.1-pro-preview).
2. Components empty → `extract_components_comprehensive()` → **OpenAI** (no Gemini path) → needs OpenAI key; otherwise fails.
3. Response has findings (+ components only if OpenAI key is present).

So in practice, **Gemini is used only for the single security-analysis call**; component extraction (and any other LLM steps) stay on OpenAI when both are configured.
