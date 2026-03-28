# Gemini vs OpenAI Security Review Parity Review

## Executive Summary

**Why Gemini has poor security review results:** A mix of (1) **no JSON-only enforcement** for Gemini (so output can be markdown-wrapped or mixed text), (2) **single-blob prompt** (system + user concatenated instead of separate system instruction), (3) **incomplete response mapping** so many fields (source_type, citation_url, full recommendation, rich metadata) are dropped or defaulted, and (4) **fragile priority parsing** that can raise and hide valid findings. The model may be producing good content, but the integration underuses it and can fail or truncate during parsing.

---

## 1. API and Request Parity

| Aspect | OpenAI | Gemini | Parity |
|--------|--------|--------|--------|
| **JSON-only output** | `response_format={"type": "json_object"}` | Not used; raw text + regex `r'\{.*\}'` | **No** – Gemini can return markdown or leading/trailing text; regex may capture wrong span or truncate. |
| **System vs user** | `messages=[{"role": "system", ...}, {"role": "user", ...}]` | Single string: `system_prompt + "\n\n" + user_prompt` | **No** – Gemini gets one blob; no `systemInstruction` or role separation. |
| **Max output tokens** | `max_completion_tokens=8000` | Not set | **No** – Gemini uses default; long analyses can be cut off. |
| **Model** | `gpt-5.1` | `models/gemini-3.1-pro-preview` | Different models; not a parity bug. |

**Impact:** Without JSON mode, Gemini may wrap JSON in markdown or add commentary, so the regex-based extraction can fail or return invalid JSON. Without system instruction, the model may not treat the long security instructions as strictly as with a dedicated system role.

---

## 2. Response Parsing Parity

| Field / behavior | OpenAI | Gemini | Parity |
|------------------|--------|--------|--------|
| **Priority** | Safe fallback: `if "P0" -> P0, elif "P2" -> P2, ... else P1` | `Priority[finding_data.get("priority", "P2")]` | **No** – Invalid value (e.g. `"P4"`, `"High"`) raises `KeyError` and can break the whole run. |
| **source_type** | Derived from `source.type` and `source_type`: INTERNAL_MANDATORY, EXTERNAL_STANDARD, BEST_PRACTICE | Always `SourceType.INTERNAL_MANDATORY` | **No** – Citations and source type are lost. |
| **citation_url** | `source_obj.get("url")` | Not set | **No** – Citation URL never set for Gemini findings. |
| **recommendation** | Full text: summary + detailed_steps + fix_code (and config/testing if present) | Only `recommendation.summary` | **No** – Detailed steps, fix code, and testing guidance are dropped. |
| **metadata** | Rich: document_summary, attack_vector (steps, preconditions, complexity, proof_of_concept), impact_analysis, recommendation_details, source_citation, etc. | Minimal: attack_vector, impact_analysis, estimated_effort, asvs_category, source (no recommendation_details, no source_citation, no document_summary) | **No** – UI and downstream consumers see much less for Gemini. |

So even when Gemini returns a full, well-structured JSON, the current Gemini path **discards** a lot of that structure and can **crash** on bad priority values.

---

## 3. Prompt Parity

- **OpenAI** uses the long system prompt from the code (OWASP, ASVS, OUTPUT SCHEMA, etc.) and a user message with document + components + context + task.
- **Gemini** uses the same logical content but:
  - Slightly shortened “ANALYSIS DEPTH REQUIREMENTS” (e.g. “FINDINGS STRUCTURE” instead of the full “FIX CODE BLOCKS” and location details).
  - Same OUTPUT SCHEMA in the prompt, but without JSON enforcement the model may still add markdown or extra text.

So prompt content is largely aligned; the main gaps are **no JSON enforcement** and **no system/user separation** for Gemini.

### Document content length (depth parity)

- **Full document always passed:** The entire document content retrieved from SQL/Pinecone is passed to both OpenAI and Gemini security analysis with **no truncation and no configuration**. Same behavior for both providers.

---

## 4. Root Causes for “Poor” Gemini Security Results

1. **Unreliable JSON extraction**  
   Regex `r'\{.*\}'` is greedy and assumes a single top-level object. If the model returns “Here is the analysis:\n```json\n{...}\n```”, the first `{` might match a different brace or the extraction can include trailing text and break `json.loads()`. That can lead to parse errors, empty findings, or fallback to “parse entire response,” which often fails.

2. **Lost structure and citations**  
   Even when parsing succeeds, `source_type`, `citation_url`, full `recommendation`, and rich `metadata` are not mapped. The UI and any logic that rely on these will show Gemini results as “poor” or incomplete compared to OpenAI.

3. **Crashes on bad priority**  
   `Priority[...]` throws on unexpected values. One malformed finding can cause the whole security analysis to raise and surface as a generic error instead of returning partial results.

4. **No max_output_tokens**  
   Long analyses may be truncated, so the last finding or the end of the JSON can be cut off, again leading to parse errors or fewer findings.

5. **Single-blob prompt**  
   System and user are concatenated. Using the API’s `systemInstruction` (and optionally clearer user content) would align behavior with OpenAI’s system/user split and can improve consistency of format and depth.

---

## 5. Recommendations (Implemented in Code)

1. **Enable JSON-only output for Gemini**  
   Use `GenerateContentConfig(response_mime_type="application/json", max_output_tokens=8000)` (or equivalent) so the model returns only JSON. Then remove or minimize reliance on regex extraction.

2. **Use system instruction**  
   Pass the security system prompt as `systemInstruction` and the document + components + task as `contents` so Gemini gets the same role separation as OpenAI.

3. **Align Finding construction with OpenAI**  
   For each finding from Gemini:
   - Parse priority with safe fallbacks (e.g. map known strings to `Priority`, default to P1 or P2).
   - Set `source_type` from `source.type` / `source_type` (same logic as OpenAI).
   - Set `citation_url` from `source.url`.
   - Build full recommendation text from recommendation object (summary + detailed_steps + fix_code + configuration_changes + testing_guidance).
   - Populate the same metadata shape as OpenAI (attack_vector, impact_analysis, recommendation_details, source_citation, document_summary, etc.).

4. **Keep regex as fallback only**  
   If after switching to JSON mode some responses still contain non-JSON text, keep a single-object regex as a fallback and log when it is used so you can track and fix edge cases.

5. **Optional: run parity tests**  
   A small script that runs the same document through both providers and compares finding count, presence of citation_url/recommendation_details, and priority distribution can catch regressions and remaining gaps.

---

## 6. Feature Routing Note

- **analyze_security** correctly routes to `_analyze_security_with_gemini` when `provider == "gemini"`.
- **extract_components** and **analyze_threats** do **not** route to Gemini; they only branch on `gpt-5-mini` and then use OpenAI. So with `DEFAULT_LLM_PROVIDER=gemini`, component extraction and threat analysis still use OpenAI. If only a Gemini key is configured, those steps can fail. For full Gemini-only operation, add Gemini branches for `extract_components` and `analyze_threats` and pass `provider` through from the analysis flow.

---

## 7. Summary Table

| Category | Issue | Fix |
|----------|--------|-----|
| API | No JSON mode | Use `response_mime_type="application/json"` and `max_output_tokens=8000` in Gemini config. |
| API | Single-blob prompt | Use `systemInstruction` for system prompt and `contents` for user content. |
| Parsing | Priority crash | Parse priority with if/elif fallbacks and a default (e.g. P1). |
| Parsing | source_type always INTERNAL | Derive from `source.type` and `source_type` (same as OpenAI). |
| Parsing | citation_url never set | Set from `source.url`. |
| Parsing | Recommendation truncated | Build full recommendation from object (summary + detailed_steps + fix_code + etc.). |
| Parsing | Minimal metadata | Build full metadata (attack_vector, impact_analysis, recommendation_details, source_citation, document_summary, etc.) as in OpenAI path. |

Once these are implemented, Gemini security review results should be on par with OpenAI in structure and robustness; any remaining differences will be model capability rather than integration gaps.

---

## 8. End-to-End Fixes Applied (Full Flow)

These issues caused “no improvement” even after response parity:

### 8.1 Only one LLM client was initialized

**Problem:** `LLMService.__init__` used `if/elif` so only the client matching `DEFAULT_LLM_PROVIDER` (from env) was created. With `DEFAULT_LLM_PROVIDER=openai`, `gemini_client` was never set, so `analyze_security(..., provider="gemini")` failed with “Gemini client is not configured.”

**Fix:** Initialize every provider for which an API key exists (openai, anthropic, gemini). Adjust `default_provider` only if the env default has no client.

### 8.2 Provider from UI/database was never used

**Problem:** The settings API stores the user’s chosen provider in the DB (`llm_provider`), but the analysis flow never read it. Analysis always used `LLMService.default_provider` from env at server startup.

**Fix:** In `AnalysisService.perform_analysis`, after `_ensure_llm_service()`, read `get_setting(db, "default", "llm_provider")` and, if the chosen provider has a client, set `self.llm_service.default_provider = chosen`. All subsequent LLM calls (including `analyze_security`) then use the selected provider.

### 8.3 Gemini call was synchronous and blocked the event loop

**Problem:** `self.gemini_client.models.generate_content(...)` is synchronous. Calling it from an async method blocked the event loop and could cause timeouts or poor behavior under load.

**Fix:** Use the async client: `async with self.gemini_client.aio as aio_client:` then `await aio_client.models.generate_content(...)`.

### Checklist for “Gemini still not improving”

1. **Env:** `GEMINI_API_KEY` set (e.g. in `backend/.env` or root `.env`); app loads it (e.g. `load_dotenv()` in `app/main.py`).
2. **DB provider:** User has selected Gemini in the UI (Settings → LLM provider), which writes `llm_provider` for user `"default"`.
3. **All clients inited:** Restart backend after adding `GEMINI_API_KEY` so `LLMService` initializes the Gemini client.
4. **Async Gemini:** Code uses `gemini_client.aio` and `await … generate_content` (see above).
5. **JSON + system instruction:** Gemini request uses `GenerateContentConfig(response_mime_type="application/json", system_instruction=..., max_output_tokens=8000)` and same Finding mapping as OpenAI.
