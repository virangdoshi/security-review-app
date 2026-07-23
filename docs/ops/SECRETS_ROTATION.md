# Secrets Rotation & Git Hygiene Runbook

This runbook covers the one-time cleanup of secrets that have been (or may have
been) committed to this repository, and the rotation required to restore a
trustworthy security posture.

**Treat every secret listed in this document as already compromised**, because
git history is public to anyone who has ever pulled or forked the repo.

---

## 1. Inventory of exposed / potentially exposed secrets

As of the cleanup performed alongside this document, the following artefacts
were tracked in git and must be considered leaked:

| Artefact | Location | What it is | Blast radius |
|---|---|---|---|
| `backend/encryption.key` | `backend/encryption.key` | Fernet symmetric key used to encrypt every stored credential in `integration_credentials` and `user_integration_credentials`. | Anyone holding this key + a dump of those tables can decrypt every stored OpenAI / Confluence / Notion / SharePoint credential. |
| `backend/app.db`, `backend/security_analysis.db`, `backend/test_db_leaks.db`, `backend/test_verification.db` | `backend/*.db` | Local SQLite snapshots from development. | May contain encrypted credentials, user data, analysis output. Assume compromised. |
| `backend/.env` (historical) | `backend/.env` | Runtime config including real API tokens. | OpenAI key, Gemini key, Pinecone key, Confluence API token, any other live secrets previously written here. |
| `.env` (historical) | repo root | Same category as `backend/.env`. | Same. |

In addition, rotate any secret that was ever injected via environment in CI,
developer shells, or operator laptops where the repo was cloned.

---

## 2. Immediate actions (rotate first, scrub history second)

Order matters. Rotate credentials **before** you scrub history, because the
history scrub is destructive and forces everyone to re-clone.

### 2.1 Rotate every potentially-leaked secret

| Provider | Rotation steps |
|---|---|
| **OpenAI** | Console → API keys → revoke the existing key → create a new key → update `OPENAI_API_KEY` in deployment secret store and each developer's local `.env`. Review the usage dashboard for unexpected activity in the revocation window. |
| **Anthropic** | Console → Keys → revoke → create → update `ANTHROPIC_API_KEY`. |
| **Google Gemini** | AI Studio → API keys → delete old → create new → update `GEMINI_API_KEY`. |
| **Pinecone** | Console → API Keys → rotate → update `PINECONE_API_KEY` and, if changed, `PINECONE_ENVIRONMENT`. |
| **Confluence / Atlassian** | `id.atlassian.com/manage-profile/security/api-tokens` → revoke the exposed token → issue a new one → update `CONFLUENCE_API_TOKEN` (and per-user stored credentials re-tested from Settings). |
| **Notion** | Internal integrations → rotate secret → update any stored values. |
| **SharePoint / Entra ID** | Azure portal → App registrations → Certificates & secrets → delete the exposed client secret → create a new one → update `SHAREPOINT_CLIENT_SECRET`. |
| **Jira** | Same as Confluence (shared Atlassian API tokens). |
| **`SECRET_KEY` (JWT signing)** | Generate a new value (`python -c "import secrets; print(secrets.token_urlsafe(48))"`), update deployment secrets. **Rotating this invalidates all outstanding JWTs** — users will be forced to log in again. This is the desired behaviour. |
| **Fernet `encryption.key`** | See section 3. This one needs a migration, not just a swap. |

### 2.2 Audit provider logs / billing

For every rotated key, check the provider's audit log and billing dashboard
for activity in the window from the first known-tracked commit up to now. Pay
special attention to:
- unfamiliar IPs
- spikes in token usage (LLM providers)
- index creations / deletions (Pinecone)
- new API tokens or apps created under the account (Atlassian / Entra)

---

## 3. Fernet encryption key rotation (stored credentials)

`backend/app/database.py:CredentialManager` uses a single Fernet key to encrypt
every row in `integration_credentials` and `user_integration_credentials`.
Rotating this key requires a small data migration, because existing ciphertext
can only be decrypted with the **old** key.

Recommended approach:

1. **Don't delete the old key yet.** Stash it somewhere outside of git
   (password manager, Secret Manager) as `ENCRYPTION_KEY_PRIMARY_PREVIOUS`.
2. **Generate a new Fernet key** and put it in your secret store as the new
   primary.
3. **Update `CredentialManager`** to accept both a primary key and an optional
   previous key. Decryption tries primary first, then falls back to previous.
   Encryption always uses the primary. (This is straightforward: use
   `cryptography.fernet.MultiFernet([primary, previous])`.)
4. **Run a migration** that reads each row, decrypts with `MultiFernet`, and
   writes back encrypted under the new primary. When the migration completes,
   drop `ENCRYPTION_KEY_PRIMARY_PREVIOUS` from the secret store.

Until we implement step 3 (tracked as part of Phase 2), the simpler — and
acceptable for this beta — path is:

- Treat **all** stored integration credentials as compromised.
- Clear both tables (`integration_credentials` and
  `user_integration_credentials`).
- Replace `backend/encryption.key` with a freshly generated one.
- Ask each user to reconnect their integrations from the Settings UI. Their
  rotated provider tokens will then be re-encrypted with the new Fernet key.

Generate a new key:

```python
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store the value in your secret manager (or, for bare-metal, a file outside the
repo) and wire it in via `GCP_ENCRYPTION_KEY_PROJECT` / `GCP_ENCRYPTION_KEY_SECRET`
(already supported) or mount it at a known path and set a new env pointer.

---

## 4. Scrubbing git history

Only do this **after** every secret has been rotated and every developer has
committed and pushed outstanding work (they will have to re-clone).

Recommended tool: [`git-filter-repo`](https://github.com/newren/git-filter-repo).

```bash
# 1. Back up the repo
git clone --mirror git@github.com:<org>/<repo>.git repo.mirror
cd repo.mirror

# 2. Remove sensitive paths from ALL history
git filter-repo \
  --invert-paths \
  --path backend/encryption.key \
  --path backend/app.db \
  --path backend/security_analysis.db \
  --path backend/test_db_leaks.db \
  --path backend/test_verification.db \
  --path backend/coverage.xml \
  --path backend.log \
  --path backend.pid \
  --path dump.rdb

# 3. Scrub inline secrets that slipped into commit messages or text files.
#    Put known literal secrets in a file `sensitive.txt`, one per line, then:
git filter-repo --replace-text sensitive.txt

# 4. Force-push the rewritten history
git push --force --mirror
```

Post-scrub checklist:
- Every developer must delete and re-clone their local copy.
- Any open pull requests must be rebased from the new `main`.
- Any CI cache / build artefact that depends on the old SHAs should be purged.
- Revoke personal access tokens that were used to clone the old history if
  there's any reason to believe they leaked alongside the repo.

---

## 5. Long-term prevention

- **Secret manager first.** Configure `GCP_ENCRYPTION_KEY_PROJECT` /
  `GCP_ENCRYPTION_KEY_SECRET` (or the equivalent for AWS/Azure) so the Fernet
  key never lives on disk in a repo-adjacent location. Same for every API key.
- **pre-commit `gitleaks` hook.** Already planned for Phase 4 CI; run locally
  with `gitleaks protect --staged`.
- **`detect-secrets` baseline** committed to the repo so newly introduced
  patterns fail CI.
- **`.gitignore` is not a safety net.** It only protects untracked files.
  Anything that was ever tracked is there forever until scrubbed.
- **Separate `.env` per environment.** Never reuse production secrets locally.
- **Rotate on a schedule** even without an incident — 90 days is a reasonable
  cadence for API tokens.

---

## 6. Quick reference: current state of this runbook

- [ ] Developer aware of every secret in Section 1 and has confirmed which are live.
- [ ] All providers in Section 2 have been rotated.
- [ ] Provider audit logs reviewed; no unexplained usage.
- [ ] New Fernet key generated and in a secret store (not in the repo).
- [ ] Stored integration credentials either migrated with `MultiFernet` or
      wiped and reconnected via the UI.
- [ ] `SECRET_KEY` rotated; users re-logged in.
- [ ] Git history scrubbed (Section 4) and force-pushed.
- [ ] Every team member has re-cloned.
- [ ] pre-commit secret scanner installed locally; Phase 4 CI wiring adds it
      as a hard gate.

Keep this checklist in a GitHub issue until it is fully ticked.
