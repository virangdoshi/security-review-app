# Local LLM (Ollama / OpenAI-compatible)

Run security analysis and chat against a local model via an OpenAI-compatible HTTP API (Ollama, LM Studio, vLLM, etc.). Embeddings still use OpenAI or Gemini when those keys are present.

## Prerequisites

1. Install and start [Ollama](https://ollama.com/).
2. Pull at least one chat model, for example:

```bash
ollama pull llama3.2
```

3. Confirm the OpenAI-compatible API is up (Ollama serves `/v1` on port 11434 by default):

```bash
curl http://127.0.0.1:11434/api/tags
```

## Configure in Settings

1. Open **Settings** in the app.
2. Under **Local (Ollama)**:
   - Set **Base URL** (default `http://127.0.0.1:11434/v1`).
   - Click **Refresh models** to load names from Ollama (`/api/tags`).
   - Select a model from the dropdown and **Save local LLM**.
3. Set **Default provider for analysis** to **Local (Ollama)**.

Only loopback and private network hosts are allowed for the base URL (SSRF protection). From Docker, use `http://host.docker.internal:11434/v1` to reach Ollama on the host.

## Environment defaults (optional)

You can seed defaults without the UI (model must still be selected/saved for the provider to be “available” if you rely on env alone with `LOCAL_LLM_MODEL` set):

```bash
LOCAL_LLM_BASE_URL=http://127.0.0.1:11434/v1
LOCAL_LLM_MODEL=llama3.2:latest
LOCAL_LLM_API_KEY=ollama
LOCAL_LLM_TIMEOUT_SECONDS=900
# Optional: cap security-analysis completion tokens (default 8192)
# LOCAL_LLM_SECURITY_MAX_TOKENS=8192
DEFAULT_LLM_PROVIDER=local
```

Per-user Settings override these values.

## Notes

- Chat Completions go to `{base_url}/chat/completions` with your selected model.
- Hybrid security review can take many minutes on mid-size local models. Default HTTP timeout is **900s**; avoid restarting the API (`--reload`) mid-run or the job will die while the UI still shows “processing” and Ollama will unload once idle.
- If the local server rejects `response_format=json_object`, the backend retries without it and still expects JSON in the reply for analysis tasks.
- Knowledge-base embeddings do not run on the local model; configure an OpenAI or Gemini API key if you need RAG.
