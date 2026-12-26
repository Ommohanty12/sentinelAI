# SentinelAI — Project Structure & Module Responsibilities

**Version:** 1.1 (Architecture Review Revision)  
**Status:** Phase 1 Technical Architecture Blueprint  
**Related Documents:** [PRD.md](file:///c:/Users/ACER/Documents/web%20dev/sentinelAI/docs/PRD.md), [SYSTEM_ARCHITECTURE.md](file:///c:/Users/ACER/Documents/web%20dev/sentinelAI/docs/SYSTEM_ARCHITECTURE.md)

---

## 1. Repository Strategy

SentinelAI uses a **unified monorepo** with clean deployment and testing boundaries:

- `frontend/` deploys independently to **Vercel** (Next.js App Router Root Directory = `frontend`).
- `backend/` deploys independently to **Render** (FastAPI API + PostgreSQL-backed durable worker loop; Root Directory = `backend`).
- `supabase/` holds version-controlled SQL migrations, composite ownership constraints, RLS policies, and PostgreSQL RPC functions.
- `docs/` holds the PRD, architecture blueprint, project layout, and phased roadmap.

---

## 2. Top-Level Directory Tree

```text
sentinelAI/
├── .github/
│   └── workflows/
│       ├── backend-ci.yml              # Ruff, mypy, unit, integration, contract, DB & security pytest suites
│       └── frontend-ci.yml             # ESLint, TypeScript typecheck, Next.js build & component tests
├── docs/
│   ├── PRD.md                          # Product Requirements Document
│   ├── SYSTEM_ARCHITECTURE.md          # Complete system, security & durability architecture
│   ├── PROJECT_STRUCTURE.md            # Repository layout & module responsibilities
│   └── IMPLEMENTATION_ROADMAP.md       # 7-phase build plan & verification gates
├── supabase/
│   ├── config.toml                     # Local Supabase CLI configuration
│   └── migrations/
│       ├── 0001_initial_schema.sql     # Core 8 domain tables, PKs, check constraints & FKs
│       ├── 0002_composite_ownership_and_indexes.sql # Composite ownership FKs, PR partial unique index & indexes
│       ├── 0003_rls_policies.sql       # RLS enablement & strict deny/select policies across all tables
│       ├── 0004_auth_triggers.sql      # Automatic profiles provisioning, role immutability & updated_at triggers
│       ├── 0005_durable_jobs_and_rpcs.sql # scan_jobs table, enqueue_pr_webhook_scan, claim_next_scan_job RPCs
│       └── 0006_oauth_states_and_rate_limits.sql # oauth_states, rate_limits & check_rate_limit RPC
├── backend/
│   ├── pyproject.toml                  # Python dependencies, ruff, mypy & pytest markers (evals vs ci)
│   ├── .env.example                    # Template for required backend environment variables
│   ├── Dockerfile                      # Container parity for Render/local testing
│   ├── app/                            # FastAPI application, services, repositories & workers
│   └── tests/                          # Unit, database/RLS, contracts, integration, security & AI eval suites
├── frontend/
│   ├── package.json                    # Node dependencies & scripts
│   ├── next.config.ts                  # Next.js configuration
│   ├── tailwind.config.ts              # Tailwind dark-first design tokens
│   ├── components.json                 # shadcn/ui configuration
│   ├── tsconfig.json                   # Strict TypeScript configuration
│   ├── .env.example                    # Public NEXT_PUBLIC_* environment variables only
│   ├── src/                            # Next.js App Router source code
│   └── tests/                          # Frontend component & E2E tests
├── .gitignore
└── README.md                           # Local setup, migration workflow & deployment guide
```

---

## 3. Backend Structure (`backend/`)

```text
backend/
├── pyproject.toml
├── .env.example
├── app/
│   ├── __init__.py
│   ├── main.py                         # FastAPI app factory, lifespan (starts durable worker loop & HTTPX client), middleware & routers
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py                   # Pydantic BaseSettings validating env vars, JWT allowlist & AES keyring at startup
│   │   ├── security.py                 # Strict JWKS/JWT verification (alg allowlist, iss, aud, exp, kid rotation), get_current_user & require_admin
│   │   ├── crypto.py                   # AES-256-GCM keyring encryption/decryption (96-bit nonce, user_id:provider AAD, key rotation)
│   │   ├── logging.py                  # Structured JSON logging + regex/input secret redaction filter
│   │   ├── exceptions.py               # Domain exception hierarchy & standardized envelope error handlers
│   │   └── rate_limit.py               # Request size guard middleware + PostgreSQL shared rate_limits RPC client
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── common.py                   # ApiResponse[T], ApiError, PaginationMeta envelopes
│   │   ├── ai_config.py                # VerifyKeyRequest, ConfigureKeyRequest, AIStatusResponse
│   │   ├── scan.py                     # SeverityLevel, ScanStatus, SecurityFinding, SecurityScanResponse, SandboxScanRequest
│   │   ├── github.py                   # GitHubInstallUrlOut, GitHubConnectRequest, RepositoryOut, WebhookAck
│   │   ├── dashboard.py                # OverviewKPIs, AnalyticsResponse, RecentActivityItem
│   │   ├── audit.py                    # AuditLogItem, AuditEventType enum
│   │   ├── user.py                     # UserProfileOut, UpdateProfileRequest, ExportDataOut, DeleteAccountRequest
│   │   └── admin.py                    # AdminMetricsOut, AdminWebhookEventOut, AdminHealthOut
│   ├── db/
│   │   ├── __init__.py
│   │   ├── client.py                   # Singleton Supabase service-role client (with explicit security warnings)
│   │   ├── base.py                     # Shared query error mapping & pagination helpers
│   │   ├── profiles_repo.py            # Profile lookups, onboarding flag, export & account deletion cascade helpers
│   │   ├── api_keys_repo.py            # Encrypted user_api_keys CRUD + key rotation batch queries (strictly user_id scoped)
│   │   ├── github_repo.py              # oauth_states single-use consume, github_installations & repositories CRUD
│   │   ├── scans_repo.py               # scan_results & security_findings persistence & user-scoped filtering
│   │   ├── webhook_events_repo.py      # webhook_events lookup & atomic enqueue RPC wrapper
│   │   ├── scan_jobs_repo.py           # PostgreSQL RPC wrappers: claim_next_scan_job, renew_lease, reschedule, fail_or_complete
│   │   ├── analytics_repo.py           # Deduplicated PR/Sandbox KPIs & time-series SQL/RPC aggregations
│   │   ├── audit_repo.py               # Append-only audit_logs writes & user-scoped reads
│   │   └── admin_repo.py               # Platform-wide aggregate metrics & webhook diagnostics (admin-only)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── secret_redactor.py          # Regex + input-literal secret extractor and output/log redactor
│   │   ├── line_grounding.py           # Separate Sandbox (1..N) vs GitHub diff-hunk line mapping & path grounding validator
│   │   ├── prompts.py                  # System instruction templates, <untrusted_code> wrappers & 14-category specs
│   │   ├── ai_analyzer.py              # Shared SecurityAnalysisService (Gemini SDK, Pydantic validation, grounding, redaction, fingerprinting)
│   │   ├── ai_key_service.py           # Key verification via minimal Gemini call, AES-GCM encryption & status management
│   │   ├── sandbox_service.py          # Orchestrates manual code scans & persists sandbox results
│   │   ├── github_auth.py              # Single-use state HMAC, OAuth code exchange, /user/installations ownership check, App JWT & token cache
│   │   ├── github_client.py            # HTTPX client for paginated PR files, PR head SHA, rate-limit header handling & COMMENT reviews
│   │   ├── diff_processor.py           # Unified patch parser, binary/deleted/lockfile filter, [L<n>] annotation & 60k-char budget
│   │   ├── markdown_formatter.py       # Formats validated findings into safe PR Markdown comments + revision HTML markers
│   │   ├── webhook_service.py          # HMAC-SHA256 verification, atomic enqueue RPC & worker wakeup signaling
│   │   ├── dashboard_service.py        # Computes KPIs, chart series & recent activity separating PR vs Sandbox
│   │   ├── audit_service.py            # Centralized helper ensuring zero secrets/code in audit metadata
│   │   └── admin_service.py            # Platform-wide operational metrics & health aggregation
│   ├── workers/
│   │   ├── __init__.py
│   │   ├── scan_worker.py              # Durable PostgreSQL scan_jobs consumer (asyncio loop, concurrency semaphore, lease recovery, standalone entrypoint)
│   │   ├── rotate_keys.py              # Administrative batch re-encryption CLI for GEMINI_ENCRYPTION_KEYS rotation
│   │   └── cleanup.py                  # Retention pruning job (oauth_states, rate_limits, expired webhook_events/scan_jobs)
│   └── api/
│       ├── __init__.py
│       ├── deps.py                     # Shared FastAPI dependencies (current_user, require_admin, request_id)
│       ├── health.py                   # GET /health (UptimeRobot endpoint + DB readiness)
│       ├── webhooks/
│       │   ├── __init__.py
│       │   └── github.py               # POST /webhook/github
│       └── v1/
│           ├── __init__.py
│           ├── router.py               # Aggregates all /api/v1/* routers
│           ├── ai_config.py            # /api/v1/ai/{verify-key, configure, status}
│           ├── sandbox.py              # POST /api/v1/scan, GET /api/v1/scan/{scan_id}
│           ├── github.py               # /api/v1/github/{install-url, connect, installations, repositories}
│           ├── dashboard.py            # /api/v1/dashboard/{overview, analytics, activity}
│           ├── scans.py                # GET /api/v1/scans, GET /api/v1/scans/{scan_id}
│           ├── audit_logs.py           # GET /api/v1/audit-logs
│           ├── users.py                # GET/PATCH/DELETE /api/v1/users/me, GET /api/v1/users/me/export
│           └── admin.py                # /api/v1/admin/{metrics, webhook-events, health}
└── tests/
    ├── conftest.py                     # Mock Supabase, mock Gemini SDK, test JWT/JWKS factory & FastAPI TestClient
    ├── unit/
    │   ├── test_crypto.py              # AES-256-GCM round-trip, 96-bit nonce uniqueness, AAD mismatch & key rotation
    │   ├── test_pydantic_schemas.py    # SecurityFinding, line range sanitization, count reconciliation
    │   ├── test_line_grounding.py      # Separate sandbox vs GitHub diff-hunk line mapping & ungrounded path rejection
    │   ├── test_secret_redactor.py     # Pattern + input-extracted literal secret scrubbing across findings & logs
    │   ├── test_diff_processor.py      # Unified patch parsing, binary/deleted filtering, truncation & partial flag
    │   ├── test_markdown_formatter.py  # Clean vs partial formatting, secret masking & revision HTML markers
    │   └── test_webhook_signature.py   # Valid, missing & tampered HMAC-SHA256 verification
    ├── database/
    │   ├── test_migrations_and_rls.py  # Verifies migrations apply cleanly, RLS blocks anon/cross-user & user_api_keys
    │   └── test_composite_ownership.py # Verifies DB rejects cross-user installation_id/scan_id links & duplicate PR revisions
    ├── contracts/
    │   ├── test_api_envelopes.py       # Validates uniform {success, message, data/error_code} across all endpoints
    │   └── test_schema_parity.py       # Validates OpenAPI JSON schema parity against documented frontend types
    ├── integration/
    │   ├── test_ai_config_api.py       # Verify, configure, masked status, rotation & delete flows
    │   ├── test_sandbox_api.py         # Deterministic mocked AI tests for SQLi, hardcoded key, clean code & error mapping
    │   ├── test_durable_worker.py      # Job claiming (SKIP LOCKED), retries, transient vs permanent errors & stale lease recovery
    │   ├── test_webhook_flow.py        # Delivery & revision idempotency, stale head_sha abort, COMMENT review posting
    │   ├── test_dashboard_api.py       # PR vs Sandbox metric separation, fingerprint deduplication & empty states
    │   └── test_admin_api.py           # Admin role enforcement & aggregate metrics without secrets/code
    ├── security/
    │   ├── test_jwt_validation.py      # Algorithm confusion ('none'/HS256 vs ES256), wrong iss/aud, expired & kid rotation
    │   ├── test_user_isolation.py      # Cross-user IDOR attempts return 404; client-supplied user_id is ignored
    │   ├── test_github_oauth_csrf.py   # Reused state, mismatched user_id state & unauthorized installation_id blocked
    │   ├── test_prompt_injection.py    # Adversarial comments in code fail to override rules or leak instructions
    │   └── test_secret_leakage.py      # Logs, exceptions, API responses & audit_logs never emit plaintext keys/secrets
    └── evals/                          # Opt-in live Gemini model-quality evaluation (excluded from default CI)
        ├── datasets/
        │   ├── sqli_cases.json
        │   ├── hardcoded_secrets_cases.json
        │   ├── clean_safe_cases.json
        │   └── prompt_injection_cases.json
        └── test_ai_benchmark.py        # Runs live gemini-2.5-flash quality checks when RUN_LIVE_AI_EVALS=1
```

### Key Architectural Separations in `backend/`

- **Durable Job Queue (`app/workers/scan_worker.py` + `app/db/scan_jobs_repo.py`):** Decouples webhook ingestion (`POST /webhook/github`) from scan execution. Runs as a managed `asyncio` task inside FastAPI `lifespan` on Render for low-cost MVP, and can also run standalone (`python -m app.workers.scan_worker`) if scaled to a separate Render Background Worker.
- **Separate Line Grounding (`app/services/line_grounding.py`):** Explicitly separates `ground_sandbox_findings(...)` (1..N snippet lines) from `ground_github_diff_findings(...)` (parsed unified diff `@@ +new_start,new_count @@` hunks).
- **Test Discipline:** Deterministic mocked tests (`unit/`, `integration/`, `security/`, `contracts/`, `database/`) run fast on every CI push; live model evaluation (`evals/`) is cleanly isolated behind `RUN_LIVE_AI_EVALS=1`.

---

## 4. Frontend Structure (`frontend/`)

```text
frontend/
├── package.json
├── next.config.ts
├── tailwind.config.ts
├── components.json
├── tsconfig.json
├── .env.example
├── src/
│   ├── middleware.ts                   # Protects private routes via supabase.auth.getUser()
│   ├── app/
│   │   ├── layout.tsx                  # Root layout (Inter + JetBrains Mono, dark theme, QueryProvider, Toaster)
│   │   ├── globals.css                 # Tailwind directives & CSS variables (#080B14, #101625, etc.)
│   │   ├── (marketing)/
│   │   │   ├── layout.tsx              # Public Navbar + Footer wrapper
│   │   │   ├── page.tsx                # Landing page (Hero, Features, How It Works, CTAs)
│   │   │   └── docs/page.tsx           # Public user & setup documentation page
│   │   ├── (auth)/
│   │   │   ├── login/page.tsx          # Email/Password + Google/GitHub OAuth login
│   │   │   ├── register/page.tsx       # Registration with email verification flow
│   │   │   ├── forgot-password/page.tsx
│   │   │   ├── reset-password/page.tsx
│   │   │   └── auth/callback/route.ts  # Supabase OAuth/email code-to-session exchange handler
│   │   ├── (onboarding)/
│   │   │   └── onboarding/page.tsx     # 4-step wizard (Welcome, Gemini Key, Connect GitHub, Summary)
│   │   ├── (dashboard)/
│   │   │   ├── layout.tsx              # Authenticated workspace shell (Sidebar + Header + Notifications)
│   │   │   ├── dashboard/page.tsx      # Overview KPIs, core charts & recent PR activity
│   │   │   ├── sandbox/page.tsx        # Monaco Editor + Language selector + Test Cases + Findings panel
│   │   │   ├── repositories/
│   │   │   │   ├── page.tsx            # Connected repos list, Connect GitHub button & monitoring toggles
│   │   │   │   └── callback/page.tsx   # Validates state & posts installation_id + code to /api/v1/github/connect
│   │   │   ├── scans/
│   │   │   │   ├── page.tsx            # Filterable Scan History table (PR & Sandbox)
│   │   │   │   └── [id]/page.tsx       # Detailed scan report & security findings inspector
│   │   │   ├── analytics/page.tsx      # Full 5-chart Recharts Security Analytics with filters
│   │   │   ├── audit-logs/page.tsx     # User operational & security audit log table
│   │   │   └── settings/page.tsx       # Tabbed Profile, AI Config, GitHub, Security & Account (Export/Delete)
│   │   └── (admin)/
│   │       └── admin/page.tsx          # Platform Admin Dashboard (metrics, webhook diagnostics & health)
│   ├── components/
│   │   ├── ui/                         # shadcn/ui primitives
│   │   ├── shared/                     # severity-badge.tsx, status-badge.tsx, empty-state.tsx, error-banner.tsx
│   │   ├── layout/                     # sidebar.tsx, header.tsx
│   │   ├── landing/                    # navbar.tsx, hero.tsx, features-grid.tsx, how-it-works.tsx, footer.tsx
│   │   ├── ai-config/                  # gemini-key-form.tsx
│   │   ├── sandbox/                    # code-editor.tsx, sample-selector.ts, findings-panel.tsx
│   │   ├── dashboard/                  # kpi-cards.tsx, charts/*, recent-activity.tsx
│   │   ├── repositories/               # repository-card.tsx
│   │   └── scans/                      # scan-filters.tsx, finding-detail-card.tsx
│   ├── lib/
│   │   ├── supabase/                   # client.ts, server.ts, middleware.ts (Auth only)
│   │   ├── api/                        # client.ts (Bearer JWT), ai-config.ts, sandbox.ts, github.ts, dashboard.ts, scans.ts, audit.ts, users.ts, admin.ts
│   │   └── utils.ts                    # Classname merge (`cn`), date/duration formatters
│   ├── hooks/                          # use-user.ts, use-ai-status.ts, use-dashboard.ts
│   └── types/
│       └── api.ts                      # TypeScript interfaces mirroring backend Pydantic schemas
└── tests/
    ├── components/                     # Vitest + React Testing Library specs
    └── e2e/                            # Playwright end-to-end specs
```

---

## 5. Naming & Engineering Conventions

1. **Contract Symmetry:** Every Pydantic schema in `backend/app/schemas/` maps 1:1 to `frontend/src/types/api.ts` using `snake_case` JSON fields, verified by `tests/contracts/test_schema_parity.py`.
2. **Database ID Distinction:** Internal primary/foreign keys use `UUID` (`id`, `installation_id`, `repository_id`, `scan_id`); external GitHub numeric identifiers always carry the `github_` prefix (`github_installation_id`, `github_repo_id`, `github_account_id`).
3. **No Secrets in Frontend:** Only `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, and `NEXT_PUBLIC_API_BASE_URL` may appear in `frontend/.env.example`.
4. **Immutable Migrations:** Applied SQL files in `supabase/migrations/` are never modified after deployment; changes require a new sequential migration file.
