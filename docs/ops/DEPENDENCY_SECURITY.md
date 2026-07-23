# Dependency security

How this repo tracks and patches known vulnerabilities in application dependencies.

## Sources of truth

| Ecosystem | Manifests | Audit |
|-----------|-----------|--------|
| Python | `backend/requirements.txt`, `backend/requirements-test.txt` | `pip-audit -r requirements.txt` (or GitHub Dependabot) |
| JavaScript | `frontend/package.json`, `frontend/package-lock.json` | `cd frontend && npm audit` |

Dependabot opens version/security PRs against this repository. Prefer merging those (or equivalent pin bumps) rather than leaving alerts open on `main`.

## Notable package choices

- **PDF extraction** uses [`pypdf`](https://pypi.org/project/pypdf/) (`DocumentService._extract_pdf_content`). Do not reintroduce `PyPDF2`; it is unmaintained and has unfixed advisories.
- Frontend transitive CVEs that Next or other parents pin below a fixed release are addressed with npm **`overrides`** in `frontend/package.json` (for example nested `postcss`, `form-data`, `sharp`).
- After bumping `pytest` to 9.x, keep **`pytest-asyncio>=1.4.0`** so the plugins remain compatible.

## After upgrading

1. Re-run `npm audit` / `pip-audit` (or confirm Dependabot alerts clear).
2. Run frontend `npm run type-check` / `npm run build` and backend `pytest` for affected areas.
3. Update docs that name libraries (for example upload/PDF notes) when the stack changes.
