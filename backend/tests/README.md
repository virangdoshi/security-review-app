# Backend tests

## Layout

```
tests/
├── unit/           # Fast, isolated tests (models, auth, tenancy, hardening)
├── integration/    # DB + HTTP with TestClient (auth, integrations)
├── e2e/            # Optional full journeys (may need running stack)
├── evals/          # Review quality / pipeline evals (optional)
└── conftest.py     # Shared DB, TestClient, auth fixtures
```

## Run

```bash
cd backend
PYTHONPATH=. pytest tests/unit tests/integration -q
```

CI runs a core hardening subset (see `.github/workflows/ci.yml`):

- `test_auth_real.py`, `test_analysis_tenancy.py`, `test_security.py`
- `test_auth_fix_verification.py`, `test_auth_rate_limit.py`
- `test_production_hardening.py`, `test_document_access.py`

## Notes

- In-memory SQLite uses `StaticPool` in `conftest.py` so TestClient worker threads share one DB.
- Legacy “demonstrate the bug” suites (session-leak demos, N+1 demos, obsolete `test_api` integration, Gemini mock suites) were removed; behavior is covered by the hardening and tenancy tests above.
