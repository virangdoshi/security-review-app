# Gemini-Based Security Review — Quick Overview

## What Actually Runs (Default: Hybrid)

1. **Env:** `ANALYSIS_APPROACH` defaults to **`hybrid`**.
2. **Flow:**  
   `AnalysisService.perform_analysis()` → **HybridSecurityAnalyzer.perform_hybrid_analysis(content)** →  
   **HybridSecurityAnalyzer._single_prompt_comprehensive_analysis(content)** →  
   **LLMService.analyze_security(components=[], content=content, provider=None)**  
   → **LLMService._analyze_security_with_gemini(...)** (when default provider is Gemini).

3. **Content:** The **full document** (no truncation) is passed into `analyze_security` and then into the Gemini user prompt. The hybrid path does **not** use the 15k-truncated prompt that appears earlier in the same method; that block is unused.

4. **Provider:** If the DB setting `llm_provider` is `gemini` (or env `DEFAULT_LLM_PROVIDER=gemini`) and the Gemini client is initialized, the security call uses **Gemini** (`_analyze_security_with_gemini`). Otherwise it uses OpenAI/Anthropic.

---

## What the Gemini Security Call Does

| Step | What happens |
|------|-------------------------------|
| **Input** | Full `content` + components list (empty in hybrid) + optional RAG `context_chunks`. |
| **Prompt** | Long **system prompt** (OWASP ASVS, MITRE, output schema, etc.) via `system_instruction`; **user prompt** = “DESIGN DOCUMENT:” + full content + “COMPONENTS IDENTIFIED:” + context + “TASK: …”. |
| **API** | `gemini_client.aio.models.generate_content(..., config=GenerateContentConfig(system_instruction=..., response_mime_type="application/json", max_output_tokens=8000))`. |
| **Model** | **`models/gemini-3.1-pro-preview`**. |
| **Output** | Raw text → output moderation → **JSON parse** (direct, then regex fallback, then `json_repair`). |
| **Mapping** | Parsed `findings` + `document_summary` → converted to app `Finding` objects (priority, source_type, recommendation, metadata, etc.). |

So: **one Gemini call** with full document, JSON-only, 8k max output tokens, then parse + map to findings.

---

## Why Review Quality Might Still Feel Weak

1. **Model behavior**  
   Gemini 3.1 Pro Preview may simply produce fewer or less detailed findings than the OpenAI model you compare to (e.g. gpt-5.1). Same prompt, different model → different depth and style.

2. **Output cap**  
   `max_output_tokens=8000` can truncate long analyses. If the model tries to return many detailed findings, the JSON can be cut off → parse/repair may drop or corrupt part of the list.

3. **Hybrid reuses a single “findings” list**  
   Hybrid expects `analyze_security` to return `findings` (and optionally `components`). It does **not** get separate OWASP/MITRE/NIST/CIS/LLM lists from this call. It maps:
   - `analysis_result["findings"]` → **owasp_findings** (all findings),
   - and tries to split **llm_findings** by `ai_related`, which our `Finding` model often doesn’t set, so “LLM-specific” can be empty.  
   So structure is flattened and some intended categorization is lost in the hybrid path.

4. **Empty components in hybrid**  
   `analyze_security` returns **findings** and **document_summary**; it does **not** return a **components** array. Hybrid therefore always gets `components = []` from this call, so “Components identified: 0” in the UI for hybrid is expected.

5. **JSON / parsing**  
   If Gemini sometimes returns markdown-wrapped or slightly invalid JSON, the regex/repair path might succeed but drop or merge findings, reducing apparent quality.

6. **Prompt length vs. attention**  
   Very long documents (e.g. 50k+ chars) in one user message might lead the model to focus less on later sections, so depth can be uneven.

---

## Summary Table

| Aspect | Status |
|--------|--------|
| Full document passed to Gemini? | Yes (no truncation in `analyze_security`). |
| Same system + user prompt as OpenAI? | Yes (parity). |
| JSON-only + system instruction? | Yes. |
| Response mapping (priority, metadata, etc.)? | Aligned with OpenAI. |
| Model | `gemini-3.1-pro-preview` (single call). |
| Max output tokens | 8000 (possible truncation for long analyses). |
| Hybrid path | Uses one `analyze_security` call; components always empty; all findings treated as OWASP; LLM-specific split often empty. |

---

## Practical Levers to Improve Quality

1. **Increase `max_output_tokens`** for Gemini (e.g. 16k) so long analyses aren’t cut off.
2. **Try a different Gemini model** (e.g. a non-preview or a model known for longer, structured outputs) and/or compare with OpenAI on the same doc to see gap.
3. **Optional: bypass hybrid for “deep” runs** — e.g. set `ANALYSIS_APPROACH=optimized` or use the traditional multi-call path so more, structured LLM calls run (component extraction, then analysis, etc.); then compare quality vs. hybrid.
4. **Log and inspect** `raw_output` / parsed findings when quality is poor (e.g. truncation, parse errors, or very few findings) to see if the limit or JSON is the bottleneck.
5. **Confirm provider** — logs should show “provider”: “gemini” and “document_chars_in_prompt”: &lt;full length&gt; so you know the full doc is really being sent to Gemini.

This is the end-to-end picture of what’s going on with the Gemini-based security review and where quality is likely limited.
