# SentinelAI — Phased Implementation Roadmap

**Version:** 1.1 (Architecture Review Revision)  
**Status:** Phase 1 Technical Architecture Blueprint  
**Related Documents:** [PRD.md](file:///c:/Users/ACER/Documents/web%20dev/sentinelAI/docs/PRD.md), [SYSTEM_ARCHITECTURE.md](file:///c:/Users/ACER/Documents/web%20dev/sentinelAI/docs/SYSTEM_ARCHITECTURE.md), [PROJECT_STRUCTURE.md](file:///c:/Users/ACER/Documents/web%20dev/sentinelAI/docs/PROJECT_STRUCTURE.md)

---

## 1. Phase Dependency Graph

```mermaid
flowchart LR
    P1["Phase 1<br/>Project Foundation"] --> P2["Phase 2<br/>Authentication &<br/>Database Security"]
    P2 --> P3["Phase 3<br/>Gemini BYOK<br/>Configuration"]
    P3 --> P4["Phase 4<br/>Shared AI Engine &<br/>Live Sandbox"]
    P3 --> P5["Phase 5<br/>GitHub App & Durable<br/>Webhook Processing"]
    P4 --> P6["Phase 6<br/>Dashboard, Analytics &<br/>Admin Features"]
    P5 --> P6
    P6 --> P7["Phase 7<br/>Testing, Deployment &<br/>Hardening"]
```

---

## 2. Phase Breakdown

### Phase 1: Project Foundation
- **Depends On:** None.
- **Scope:**
  1. Complete and approve Phase 1 architecture documentation (`SYSTEM_ARCHITECTURE.md`, `PROJECT_STRUCTURE.md`, `IMPLEMENTATION_ROADMAP.md`).
  2. Scaffold monorepo directories (`frontend/`, `backend/`, `supabase/migrations/`, `.github/workflows/`).
  3. Initialize `backend/pyproject.toml` (FastAPI, Pydantic v2, HTTPX, `supabase`, `google-genai`, `cryptography`, `pyjwt`, `pytest`, `ruff`, `mypy`) and `backend/.env.example`.
  4. Initialize `frontend/` (Next.js App Router, TypeScript strict mode, Tailwind CSS dark theme `#080B14`, `shadcn/ui`, `lucide-react`, `recharts`, `@supabase/ssr`) and `frontend/.env.example`.
  5. Configure CI pipelines (`backend-ci.yml`, `frontend-ci.yml`) and `app/core/config.py`, `app/core/logging.py` (with secret redaction filter), `app/core/exceptions.py`, `app/schemas/common.py`, and `GET /health`.
- **Verification Gate:**
  - `uvicorn app.main:app` boots cleanly when valid env vars are supplied and fails fast on missing `GEMINI_ENCRYPTION_KEYS` or `SUPABASE_URL`.
  - `GET /health` returns standardized health JSON (`200 OK`).
  - Frontend builds (`npm run build`) and passes typecheck/lint with zero errors.
  - Log redaction unit check confirms secret regexes are scrubbed from structured JSON logs.

---

### Phase 2: Authentication & Database Security
- **Depends On:** Phase 1.
- **Scope:**
  1. **Supabase Migrations (`supabase/migrations/`):**
     - `0001_initial_schema.sql`: Core 8 tables (`profiles`, `user_api_keys`, `github_installations`, `repositories`, `scan_results`, `security_findings`, `webhook_events`, `audit_logs`).
     - `0002_composite_ownership_and_indexes.sql`: Composite ownership FKs (`(installation_id, user_id)`, `(repository_id, user_id)` with PG15 `ON DELETE SET NULL (repository_id)`, `(scan_id, user_id)`), PR revision partial unique index, and query indexes.
     - `0003_rls_policies.sql`: Enable RLS on all tables; `auth.uid() = user_id` `SELECT` policies on user tables; total `anon`/`authenticated` denial on `user_api_keys`, `webhook_events`, `scan_jobs`, `oauth_states`, and `rate_limits`.
     - `0004_auth_triggers.sql`: `on_auth_user_created` profile creation (`role='user'`) + `role` immutability trigger + `updated_at` triggers.
     - `0005_durable_jobs_and_rpcs.sql` & `0006_oauth_states_and_rate_limits.sql`: Durable queue tables and PostgreSQL RPCs (`enqueue_pr_webhook_scan`, `claim_next_scan_job`, `check_rate_limit`).
  2. **Backend Auth & Rate Limiting:**
     - Implement `app/core/security.py`: Strict JWKS/JWT verification (algorithm allowlist, `iss`, `aud`, `exp`, `sub`, `kid` rotation refresh), `get_current_user`, and DB-backed `require_admin`.
     - Implement `app/core/rate_limit.py` (request size guards + PG `check_rate_limit` RPC).
     - Implement `app/db/profiles_repo.py` and `app/api/v1/users.py` (`GET/PATCH /users/me`, `export`, `DELETE /users/me`).
  3. **Frontend Auth & Landing Page:**
     - Build `(marketing)/page.tsx` (Landing Page per PRD Module 1).
     - Configure Supabase Auth (Email/Password + Google + GitHub OAuth), `(auth)/*` pages, `/auth/callback/route.ts`, and `middleware.ts` (`supabase.auth.getUser()`).
- **Verification Gate:**
  - `tests/database/test_migrations_and_rls.py`: `authenticated` Supabase client cannot read `user_api_keys`, `webhook_events`, or another user's rows.
  - `tests/database/test_composite_ownership.py`: PostgreSQL rejects inserting a `repository` or `security_finding` referencing another user's parent record.
  - `tests/security/test_jwt_validation.py`: Rejects `alg=none`, mismatched `alg`, wrong `iss`/`aud`, and expired JWTs; handles `kid` rotation refresh.
  - Unauthenticated requests to `/dashboard` redirect to `/login`; FastAPI ignores any client-supplied `user_id`.

---

### Phase 3: Gemini BYOK Configuration
- **Depends On:** Phase 2.
- **Scope:**
  1. **Backend Encryption & Key Lifecycle:**
     - Implement `app/core/crypto.py`: AES-256-GCM with 96-bit random nonce, `user_id:provider` AAD, `v1:<key_id>:<nonce>:<ct>` format, and multi-key keyring lookup.
     - Implement `app/workers/rotate_keys.py` for zero-downtime key rotation.
     - Implement `app/db/api_keys_repo.py`, `app/db/audit_repo.py`, `app/services/audit_service.py`, and `app/services/ai_key_service.py`.
     - Implement `app/api/v1/ai_config.py`: `POST /api/v1/ai/verify-key`, `POST /api/v1/ai/configure`, `GET /api/v1/ai/status`, `DELETE /api/v1/ai/configure` (using `SecretStr` inputs and `key_hint` masked outputs).
  2. **Frontend Onboarding & AI Config UI:**
     - Build `GeminiKeyForm` component (show/hide toggle, Google AI Studio link, Verify, Save, Replace, Delete, masked status, last verified timestamp).
     - Build `/onboarding` 4-step wizard (Welcome → Gemini Key → Connect GitHub / Skip → Complete).
- **Verification Gate:**
  - `tests/unit/test_crypto.py`: Nonces never repeat; decrypting with wrong `user_id` AAD fails; `k1` -> `k2` key rotation re-encrypts seamlessly.
  - `tests/integration/test_ai_config_api.py`: Valid/invalid key verification, masked `key_hint` in `GET /status`, key deletion, and `audit_logs` entries written without secrets.
  - `tests/security/test_secret_leakage.py`: Confirm plaintext Gemini keys never appear in HTTP responses, exception payloads, logs, or `audit_logs`.

---

### Phase 4: Shared AI Scanning Engine & Live Sandbox
- **Depends On:** Phase 3.
- **Scope:**
  1. **Shared AI Engine, Validation & Grounding:**
     - Implement `app/schemas/scan.py` (`SeverityLevel`, `ScanStatus`, `SecurityFinding`, `SecurityScanResponse`, count reconciliation, line range sanity).
     - Implement `app/services/secret_redactor.py` (extracts secret literals from original input + scrubs patterns and extracted literals from findings/logs).
     - Implement `app/services/line_grounding.py` (separate `ground_sandbox_findings` `1..N` validator vs `ground_github_diff_findings` unified diff hunk validator; rejects ungrounded `file_path`s).
     - Implement `app/services/prompts.py` (system instruction isolation, 14 categories, false-positive rules, `<untrusted_code>` escaping).
     - Implement `app/services/ai_analyzer.py` (ephemeral `genai.Client`, `gemini-2.5-flash` JSON Schema mode, `45s` timeout, structured error mapping, SHA-256 fingerprinting).
  2. **Interactive Sandbox:**
     - Implement `app/db/scans_repo.py`, `app/services/sandbox_service.py`, and `app/api/v1/sandbox.py` (`POST /api/v1/scan` with shared PG rate limit & `50 KB` code cap, `GET /api/v1/scan/{scan_id}`).
     - Build `/sandbox` page with lazy-loaded `@monaco-editor/react`, 5 languages (`Python`, `JavaScript`, `TypeScript`, `Java`, `PHP`), 3 preloaded PRD test cases (SQL Injection, Hardcoded API Key, Clean Safe Code), and `FindingsPanel`.
- **Verification Gate:**
  - `tests/unit/test_pydantic_schemas.py`, `test_line_grounding.py`, `test_secret_redactor.py`: Rejects hallucinated file paths, nulls/drops ungrounded lines, scrubs input secrets from AI output.
  - `tests/security/test_prompt_injection.py`: Injection strings inside code comments fail to override schema or suppress findings.
  - `tests/integration/test_sandbox_api.py`: Deterministic mocked tests verify SQLi, Hardcoded Secret (redacted), Clean Code (`findings: []`), and Gemini `401`/`429`/timeout error handling.
  - Optional manual `tests/evals/test_ai_benchmark.py` (`RUN_LIVE_AI_EVALS=1`) verified against live Gemini API on the 3 PRD test cases.

---

### Phase 5: GitHub App Integration & Durable Webhook Processing
- **Depends On:** Phase 3 & Phase 4.
- **Scope:**
  1. **GitHub Identity Binding & Repository Management:**
     - Register SentinelAI GitHub App (`Metadata: Read`, `Contents: Read`, `Pull requests: Read & Write`; User OAuth during installation enabled).
     - Implement `app/services/github_auth.py` (single-use `oauth_states` DB-backed CSRF `state`, OAuth `code` exchange, `GET /user/installations` ownership check, RS256 App JWT, in-memory cached Installation Access Token).
     - Implement `app/services/github_client.py` (paginated PR files, live PR head SHA check, GitHub rate-limit header handling, `POST /pulls/{pr}/reviews` hardcoded `event="COMMENT"`).
     - Implement `app/db/github_repo.py` and `app/api/v1/github.py` (`install-url`, `connect`, `installations`, `repositories`, `PATCH/DELETE repositories/{id}`).
     - Build `/repositories` and `/repositories/callback` frontend pages.
  2. **Durable Webhook Receiver & Worker Loop:**
     - Implement `app/services/diff_processor.py` (parse unified `@@ +new_start,new_count @@` hunks, filter deleted/binary/lockfiles, annotate `[L<n>]`, 60k-char budget, `partial` flag).
     - Implement `app/services/markdown_formatter.py` (PRD 7.39 Markdown format, redacted evidence, `<!-- sentinelai-review sha:<head_sha> -->` marker, clean vs partial distinction).
     - Implement `app/db/webhook_events_repo.py`, `app/db/scan_jobs_repo.py`, `app/services/webhook_service.py`, `app/api/webhooks/github.py` (`POST /webhook/github`), and `app/workers/scan_worker.py` (integrated into FastAPI `lifespan` + standalone worker entrypoint).
- **Verification Gate:**
  - `tests/security/test_github_oauth_csrf.py`: Reused `state`, mismatched user `state`, and unowned `installation_id` are rejected (`400`/`403`).
  - `tests/unit/test_webhook_signature.py` & `test_diff_processor.py`: Invalid `X-Hub-Signature-256` returns `401`; removed/binary/lockfiles excluded; diff hunk line numbers map accurately to new-file lines.
  - `tests/integration/test_durable_worker.py` & `test_webhook_flow.py`:
    - `POST /webhook/github` persists `webhook_events`, `scan_results`, and `scan_jobs` before returning `202`.
    - Duplicate `delivery_id` returns `200 duplicate_ignored`; duplicate `(repository_id, pr_number, head_sha)` returns `200 duplicate_revision`.
    - Concurrent workers cannot claim the same job (`FOR UPDATE SKIP LOCKED`); expired leases are recovered; transient errors retry with backoff; stale `head_sha` aborts comment publishing; review always uses `event="COMMENT"`.

---

### Phase 6: Dashboard, Analytics, History, Settings & Admin Features
- **Depends On:** Phase 4 & Phase 5.
- **Scope:**
  1. **User Dashboard, History, Audit Logs & Settings:**
     - Implement `app/db/analytics_repo.py`, `app/services/dashboard_service.py`, `app/api/v1/dashboard.py`, `app/api/v1/scans.py`, and `app/api/v1/audit_logs.py`.
     - Enforce strict separation between `github_pr` and `sandbox` metrics, `fingerprint` deduplication per PR `head_sha`, and `failed`-scan exclusion from latency averages.
     - Build `/dashboard`, `/analytics` (5 Recharts charts + date/repo/type filters + empty states), `/scans` & `/scans/[id]`, `/audit-logs`, and `/settings` (Profile, AI Config, GitHub, Security, Export/Delete Account).
  2. **Admin Dashboard (PRD Module 15):**
     - Implement `app/db/admin_repo.py`, `app/services/admin_service.py`, and `app/api/v1/admin.py` (`metrics`, `webhook-events`, `health`) strictly guarded by `require_admin`.
     - Build `/admin` frontend console displaying aggregate stats, failed webhook diagnostics, and queue/DB health (zero private keys or source code).
- **Verification Gate:**
  - `tests/integration/test_dashboard_api.py`: Sandbox scans never inflate `total_prs_scanned`; PR rescans do not double-count identical `fingerprint` findings; failed scans are excluded from latency averages.
  - `tests/integration/test_admin_api.py`: Non-admin users receive `403 Forbidden`; admin responses exclude secrets and repository contents.
  - `tests/security/test_user_isolation.py`: Cross-user access attempts to `/scans/{id}`, `/repositories/{id}`, and `/audit-logs` return `404` or empty user-scoped results.

---

### Phase 7: Testing, Deployment & Hardening
- **Depends On:** Phase 6.
- **Scope:**
  1. **Comprehensive Verification Suite:**
     - Run `tests/contracts/test_api_envelopes.py` and `test_schema_parity.py` verifying all API envelopes and Pydantic ↔ TypeScript parity.
     - Run Playwright E2E suite (`frontend/tests/e2e/`) covering Register → Onboarding + Gemini Key → Sandbox Test Cases → Connect GitHub → Test PR Webhook → PR Review Posted → Dashboard Updated.
     - Run full `pytest` suite (`unit/`, `database/`, `contracts/`, `integration/`, `security/`) and optional live AI evaluation benchmark (`tests/evals/`).
  2. **Production Deployment & Hardening:**
     - Apply all Supabase migrations (`0001`–`0006`), configure OAuth redirect URLs, and verify RLS policies in the hosted project.
     - Deploy `backend/` to **Render** with all required secrets (`GEMINI_ENCRYPTION_KEYS`, `GITHUB_PRIVATE_KEY`, `GITHUB_WEBHOOK_SECRET`, `STATE_SIGNING_SECRET`, `ALLOWED_JWT_ALGORITHMS`, `FRONTEND_URL`).
     - Deploy `frontend/` to **Vercel** with public `NEXT_PUBLIC_*` variables only.
     - Configure **UptimeRobot** monitor polling `https://<render-host>/health` every 5 minutes and schedule `app/workers/cleanup.py` retention pruning.
     - Finalize `README.md` with setup, testing, key-rotation, and deployment runbooks.
- **Verification Gate (PRD Section 19 Definition of Done):**
  - All 18 PRD MVP Definition-of-Done items verified end-to-end on the deployed Vercel + Render + Supabase + GitHub App stack.
  - Zero critical/high findings in CI security/lint checks (`ruff`, `mypy`, `npm run lint`, `pytest`).
