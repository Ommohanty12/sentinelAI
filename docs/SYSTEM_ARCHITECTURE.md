# SentinelAI — System Architecture Specification

**Version:** 1.1 (Architecture Review Revision)  
**Status:** Phase 1 Technical Architecture Blueprint  
**Source of Truth:** [PRD.md](file:///c:/Users/ACER/Documents/web%20dev/sentinelAI/docs/PRD.md)  

---

## Table of Contents

1. [Architectural Overview & Design Decisions](#1-architectural-overview--design-decisions)
2. [High-Level System Architecture](#2-high-level-system-architecture)
3. [Frontend Architecture (Next.js App Router)](#3-frontend-architecture-nextjs-app-router)
4. [Backend Architecture (FastAPI)](#4-backend-architecture-fastapi)
5. [Authentication, JWT Validation & Tenant Isolation](#5-authentication-jwt-validation--tenant-isolation)
6. [Gemini API Key Encryption & Key Rotation Lifecycle](#6-gemini-api-key-encryption--key-rotation-lifecycle)
7. [GitHub Integration Security & Identity Binding](#7-github-integration-security--identity-binding)
8. [Durable GitHub Webhook Processing & Dual Idempotency](#8-durable-github-webhook-processing--dual-idempotency)
9. [AI Security Analysis Pipeline & Line Grounding](#9-ai-security-analysis-pipeline--line-grounding)
10. [Pydantic Structured Response Validation & Secret Redaction](#10-pydantic-structured-response-validation--secret-redaction)
11. [Sandbox Scanning Workflow](#11-sandbox-scanning-workflow)
12. [Supabase Database Schema, Composite Ownership & RLS](#12-supabase-database-schema-composite-ownership--rls)
13. [Dashboard, Admin Analytics & API Contracts](#13-dashboard-admin-analytics--api-contracts)
14. [Reliability, Operational Limits, Retention & Deletion](#14-reliability-operational-limits-retention--deletion)
15. [Error Handling, Audit Logging & Observability](#15-error-handling-audit-logging--observability)
16. [Security Architecture & Threat Mitigations](#16-security-architecture--threat-mitigations)
17. [Deployment & Infrastructure Architecture](#17-deployment--infrastructure-architecture)

---

## 1. Architectural Overview & Design Decisions

SentinelAI is a multi-user SaaS application built on a decoupled **Next.js (Vercel)** frontend, a stateless **FastAPI (Render)** backend with a PostgreSQL-backed durable worker loop, and **Supabase (PostgreSQL + Auth + RLS)** as the persistent identity and data plane.

| Decision Area | Chosen Approach | Rationale & Trade-offs |
|---|---|---|
| **Repository Layout** | Single monorepo with `frontend/`, `backend/`, `supabase/`, and `docs/` | Aligns cross-stack schemas and migrations in one repo while keeping Vercel (`frontend/`) and Render (`backend/`) deployments independently rooted. |
| **Tenant Isolation & DB Access** | Frontend uses Supabase SDK only for Auth; **all domain data operations run through FastAPI (`service_role`)**, backed by explicit `user_id` query scoping, PostgreSQL **composite ownership foreign keys**, and **RLS** | Centralizes key masking, encryption, analytics deduplication, and audit logging. Because `service_role` bypasses RLS, composite foreign keys and mandatory `user_id` scoping in repository methods enforce defense-in-depth against cross-tenant data access. |
| **JWT Validation** | Strict asymmetric JWKS verification (`ES256` / `RS256` via cached Supabase JWKS with `kid` rotation refresh) or pinned `HS256` verification, validating `iss`, `aud`, `exp`, and `sub` | Eliminates per-request Auth network calls while rejecting algorithm-confusion attacks, forged claims, and stale tokens, with seamless handling of Supabase signing-key rotation. |
| **API Key Encryption** | **AES-256-GCM** with fresh 96-bit random nonce, `user_id:provider` AAD, and versioned `encryption_key_id` (`v1:<key_id>:<nonce>:<ct>`) | Guarantees confidentiality and integrity, prevents ciphertext swapping across users via AAD, and enables zero-downtime master key rotation. |
| **Durable Webhook Queue** | **PostgreSQL-backed job queue (`scan_jobs`)** claimed atomically via `FOR UPDATE SKIP LOCKED` RPC + lease expiration + immediate wakeup signal | Avoids losing in-flight PR scans when Render restarts or scales, requires zero external Redis/Celery cost for MVP, and supports safe retries and stale-lease recovery. |
| **Dual Idempotency** | Delivery-level `UNIQUE (delivery_id)` on `webhook_events` **plus** PR revision-level partial unique index on `(repository_id, pr_number, head_sha)` | Prevents duplicate webhook deliveries and concurrent PR review posting for identical commits while still permitting retries of failed revisions. |
| **GitHub Identity Binding** | Explicit separation of **GitHub App Installation** (repo access) and **GitHub OAuth** (user identity), bound via single-use DB-tracked CSRF `state` and `GET /user/installations` check | Prevents installation-hijacking and CSRF attacks where an attacker binds another user's `installation_id` to their SentinelAI account. |
| **Shared Rate Limiting** | PostgreSQL-backed sliding/fixed-window rate limit RPC (`rate_limits`) shared across all backend workers | Enforces consistent per-user and per-IP quotas across multiple Render workers/instances without requiring Redis. |
| **AI Model & Grounding** | `google-genai` (`gemini-2.5-flash`) with JSON Schema mode, untrusted-code framing, diff-hunk line mapping, Pydantic validation, and input-aware secret redaction | Produces structured findings, rejects hallucinated paths/lines, never executes submitted code, and redacts any secret present in the original input. |

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["User Layer"]
        Browser["Developer Browser (Next.js App)"]
        GitHubUI["GitHub Pull Request UI"]
    end

    subgraph Vercel["Vercel Hosting"]
        NextJS["Next.js App Router (SSR + Client UI)"]
    end

    subgraph Supabase["Supabase Platform"]
        SupaAuth["Supabase Auth + JWKS (Email, Google, GitHub OAuth)"]
        SupaDB[("PostgreSQL + RLS + Composite FKs + scan_jobs Queue")]
    end

    subgraph Render["Render Hosting"]
        FastAPI["FastAPI API Server (Auth, Sandbox, Webhook Receiver)"]
        DurableWorker["Durable Scan Worker (Atomic Claim + Lease Recovery)"]
    end

    subgraph External["External Services"]
        Gemini["Google Gemini API (User-Provided BYOK)"]
        GitHubAPI["GitHub REST API & App Auth"]
        Uptime["UptimeRobot Monitor"]
    end

    Browser -->|"HTTPS / Auth Session"| NextJS
    Browser -->|"Sign Up / Login / OAuth"| SupaAuth
    NextJS -->|"HTTPS + Bearer JWT"| FastAPI
    FastAPI -->|"Fetch JWKS (Cached + kid Rotation)"| SupaAuth
    FastAPI -->|"Service Role (Explicit user_id Scoped)"| SupaDB
    FastAPI -->|"Sandbox Scan (Ephemeral BYOK Client)"| Gemini
    GitHubUI -->|"Webhook POST /webhook/github"| FastAPI
    FastAPI -->|"Persist webhook_events + scan_results + scan_jobs -> 202"| SupaDB
    DurableWorker -->|"Claim Job (FOR UPDATE SKIP LOCKED)"| SupaDB
    DurableWorker -->|"Fetch PR Diff & Post COMMENT Review"| GitHubAPI
    DurableWorker -->|"Analyze Diff (Ephemeral BYOK Client)"| Gemini
    DurableWorker -->|"Persist Findings, Status & Audit Logs"| SupaDB
    Uptime -->|"GET /health"| FastAPI
```

---

## 3. Frontend Architecture (Next.js App Router)

### 3.1 Rendering & Routing Strategy

The frontend uses **Next.js App Router** with TypeScript, Tailwind CSS, and `shadcn/ui` following a dark-first cybersecurity palette (`#080B14` primary background, `#101625` secondary surface, `#151E30` cards, `#6366F1` primary accent, `#8B5CF6` secondary accent, Inter + JetBrains Mono fonts).

| Route Group | Paths | Rendering Mode | Auth Guard | Purpose |
|---|---|---|---|---|
| `(marketing)` | `/`, `/docs` | Server Components (SSG/SSR) | Public | Landing page (Navbar, Hero, Features, How It Works, Footer) & public documentation. |
| `(auth)` | `/login`, `/register`, `/forgot-password`, `/reset-password`, `/auth/callback` | Client + Route Handler | Public (authenticated users redirected to `/dashboard`) | Supabase Auth registration, login, OAuth PKCE callback, password reset. |
| `(onboarding)` | `/onboarding` | Client Wizard | Authenticated | 4-step wizard: Welcome → Gemini Key → Connect GitHub (skippable) → Setup Summary. |
| `(dashboard)` | `/dashboard`, `/sandbox`, `/repositories`, `/repositories/callback`, `/scans`, `/scans/[id]`, `/analytics`, `/audit-logs`, `/settings` | Hybrid SSR Shell + Client Views | Authenticated (`middleware.ts`) | Isolated user workspace with shared Sidebar + Topbar layout. |
| `(admin)` | `/admin` | SSR + Client Views | Authenticated + Backend `require_admin` | Platform-wide operational metrics, failed webhook inspection, system health. |

### 3.2 Session & Middleware Protection

1. **`@supabase/ssr` Cookie Management:** Auth cookies are managed securely via Next.js server/middleware helpers.
2. **`middleware.ts`:** Guards `/dashboard/:path*`, `/onboarding/:path*`, `/sandbox/:path*`, `/repositories/:path*`, `/scans/:path*`, `/analytics/:path*`, `/audit-logs/:path*`, `/settings/:path*`, and `/admin/:path*` by calling `supabase.auth.getUser()` (server-verified against Supabase Auth, never trusting unverified local `getSession()` alone).
3. **Frontend Role Checks Are Non-Authoritative:** Admin visibility in the UI is checked against `GET /api/v1/users/me` and `GET /api/v1/admin/metrics`; FastAPI enforces `403 Forbidden` for any non-admin caller.

### 3.3 API Communication & State Management

- **Typed API Client (`src/lib/api/client.ts`):**
  - Attaches `Authorization: Bearer <access_token>` from the active Supabase session to requests sent to `NEXT_PUBLIC_API_BASE_URL`.
  - **Never sends `user_id` in request bodies or query strings** to identify the caller; FastAPI derives `user_id` exclusively from the verified JWT.
  - Parses `{ success, message, data, error_code }` envelopes and surfaces clear user-facing error banners (`AI_KEY_INVALID`, `AI_QUOTA_EXCEEDED`, `RATE_LIMITED`, etc.).
- **Data Fetching & Charts:** Uses **TanStack Query** for caching/refetching and **Recharts** for the 5 analytics visualizations with explicit zero-data empty states.
- **Interactive Sandbox (`/sandbox`):** Uses lazy-loaded `@monaco-editor/react` (`ssr: false`), language selector (`python`, `javascript`, `typescript`, `java`, `php`), and the 3 PRD preloaded test cases (SQL Injection, Hardcoded API Key, Clean Safe Code).

---

## 4. Backend Architecture (FastAPI)

### 4.1 Layered Modular Design

```
HTTP Request
   │
   ▼
[1. Middleware Layer] ──► Request ID, CORS, Request Size Limit, PG Rate Limit, Exception Handler
   │
   ▼
[2. Router Layer] ──► Auth Dependency (`get_current_user` / `require_admin`), Envelope Serialization
   │
   ▼
[3. Service Layer] ──► AI Analyzer, Key Crypto, GitHub OAuth/App, Webhook Enqueue, Analytics, Audit
   │
   ▼
[4. Worker Layer] ──► Durable PostgreSQL `scan_jobs` Consumer (`FOR UPDATE SKIP LOCKED` + Lease Renewal)
   │
   ▼
[5. Repository Layer] ──► Supabase `service_role` Queries (Mandatory `user_id` Scoping + RPCs)
   │
   ▼
[6. Schema Layer] ──► Pydantic v2 Request/Response Models + AI Output Validators
```

### 4.2 Standardized Response Envelope

All `/api/v1/*` endpoints return:

```json
// Success
{
  "success": true,
  "message": "Scan completed successfully",
  "data": {}
}

// Error
{
  "success": false,
  "message": "Human-readable error without secrets or stack traces",
  "error_code": "AI_PROVIDER_ERROR"
}
```

### 4.3 Cross-Cutting Guardrails

- **CORS:** Restricted to exact `FRONTEND_URL` origin (plus localhost in `ENVIRONMENT=development` only).
- **Request Size Limits:** ASGI middleware rejects payloads `> 1 MB` on `/api/v1/*` (and `> 512 KB` on `/api/v1/scan`) and `> 5 MB` on `/webhook/github` before buffering large bodies.
- **Shared HTTP Client:** Managed `httpx.AsyncClient` initialized in FastAPI `lifespan` with explicit timeouts (`connect=5.0s`, `read=15.0s`).

---

## 5. Authentication, JWT Validation & Tenant Isolation

### 5.1 Critical Service-Role Security Boundary

> [!CAUTION]
> FastAPI uses `SUPABASE_SERVICE_ROLE_KEY` to perform privileged operations (encrypting/decrypting `user_api_keys`, inserting `webhook_events`, claiming `scan_jobs`, and computing admin metrics). **The Supabase `service_role` key bypasses ALL PostgreSQL Row Level Security (RLS) policies.**

Because `service_role` bypasses RLS, tenant isolation relies on **three simultaneous enforcement layers**:

1. **Untrusted Client Identity Prohibition:** Backend routes **never** accept or trust a `user_id` supplied in request bodies, query parameters, or custom headers. `user_id` is always extracted from the verified JWT `sub` claim.
2. **Mandatory Repository Scoping:** Every user-domain repository method (`scans_repo`, `github_repo`, `api_keys_repo`, `analytics_repo`, `audit_repo`, `profiles_repo`) requires `user_id: UUID` as its first parameter and enforces `.eq("user_id", str(user_id))` on every query. Unowned resource lookups return `404 Not Found` (preventing IDOR existence leaks).
3. **Database-Level Composite Ownership & RLS:** Composite foreign keys prevent cross-user relationship linkage even in buggy privileged writes, and RLS blocks direct cross-user or secret access via `anon`/`authenticated` Supabase PostgREST keys.

### 5.2 Strict Backend JWT Validation

`get_current_user` (`app/core/security.py`) validates every `Authorization: Bearer <token>` using `PyJWT`:

1. **Header Inspection & Algorithm Allowlist:**
   - Parse unverified header solely to read `alg` and `kid`.
   - Enforce a strict **server-configured algorithm allowlist** (`ALLOWED_JWT_ALGORITHMS`, e.g., `["ES256"]` for modern Supabase JWKS asymmetric signing, or `["HS256"]` when explicitly configured for legacy Supabase shared secret). **Explicitly reject `"none"` or mismatched algorithms.**
2. **JWKS Fetching & Key Rotation:**
   - Fetch public keys from `${SUPABASE_URL}/auth/v1/.well-known/jwks.json` and cache them in memory (`TTL = 3600s`) indexed by `kid`.
   - If an incoming token presents an unknown `kid` (indicating Supabase key rotation), perform **at most one** forced JWKS refresh per 60-second cooldown window before rejecting the token as `401`.
3. **Mandatory Claim Verification:**
   - `verify_signature=True`
   - `require=["exp", "iat", "sub", "aud", "iss"]`
   - `issuer = f"{SUPABASE_URL}/auth/v1"`
   - `audience = "authenticated"`
   - `leeway = 10` seconds for minor clock skew on `exp`.
4. **Identity Extraction:** Parse `UUID(claims["sub"])` as `AuthenticatedUser.id`. Never trust `role` claims inside the JWT for application admin status; `require_admin` queries `public.profiles.role` from PostgreSQL for `current_user.id` and enforces `role == 'admin'`.

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer Browser
    participant Next as Next.js + middleware.ts
    participant SupaAuth as Supabase Auth & JWKS
    participant API as FastAPI JWT Guard
    participant DB as Supabase PostgreSQL

    User->>Next: Login / Signup / OAuth
    Next->>SupaAuth: Authenticate (Email or Google/GitHub OAuth)
    SupaAuth-->>Next: Session (Access JWT + Refresh Token)
    Note over DB: Trigger creates profiles row (role='user')
    User->>Next: Access /dashboard
    Next->>SupaAuth: middleware.ts calls getUser()
    SupaAuth-->>Next: Verified User Session
    Next->>API: Request with Authorization: Bearer <JWT>
    API->>API: Check alg in allowlist (reject 'none'/unexpected)
    API->>SupaAuth: Lookup kid in cached JWKS (refresh once on miss)
    API->>API: Verify signature, exp, iss, aud & extract sub (user_id)
    alt Invalid / Expired / Mismatched Claims
        API-->>Next: 401 Unauthorized (AUTH_TOKEN_INVALID)
    else Valid JWT
        API->>DB: Query WHERE user_id = JWT.sub (Service Role)
        DB-->>API: Tenant-Isolated Rows
        API-->>Next: 200 OK {success: true, data: ...}
    end
```

---

## 6. Gemini API Key Encryption & Key Rotation Lifecycle

### 6.1 AES-256-GCM Encryption Specification

SentinelAI strictly follows **Bring Your Own Key (BYOK)**:

- **Cipher:** **AES-256-GCM** (`cryptography.hazmat.primitives.ciphers.aead.AESGCM`).
- **Nonce:** Unique 96-bit (12-byte) random nonce (`os.urandom(12)`) generated per encryption call. Never reused.
- **Additional Authenticated Data (AAD):** `f"{user_id}:{provider}".encode("utf-8")`. If an encrypted blob is copied to another user's row, decryption fails with `InvalidTag`.
- **Envelope Format:** Stored in `user_api_keys.encrypted_api_key` alongside `user_api_keys.encryption_key_id`:
  ```text
  v1:<key_id>:<base64url(nonce_12B)>:<base64url(ciphertext_plus_16B_tag)>
  ```
- **Keyring Configuration:**
  - `GEMINI_ENCRYPTION_KEYS`: JSON map of key IDs to 32-byte base64url keys (e.g., `{"k1": "<base64url-32B>", "k2": "<base64url-32B>"}`).
  - `GEMINI_ACTIVE_KEY_ID`: Key ID used for all new encryptions (e.g., `"k2"`).
  - Startup validation ensures `GEMINI_ACTIVE_KEY_ID` exists in `GEMINI_ENCRYPTION_KEYS` and every key decodes to exactly 32 bytes.

### 6.2 Key Rotation Procedure (Zero-Downtime)

1. **Add New Key:** Generate a new 256-bit key (`k2`), add it to `GEMINI_ENCRYPTION_KEYS` while retaining `k1`, and keep `GEMINI_ACTIVE_KEY_ID="k1"` initially across multi-instance rollouts (or set `k2` active once all instances hold `k2`).
2. **Activate New Key:** Set `GEMINI_ACTIVE_KEY_ID="k2"` and redeploy Render. New configurations/updates encrypt with `k2`; reads parse `<key_id>` from the envelope to decrypt with `k1` or `k2`.
3. **Batch Re-Encryption:** Run the backend administrative rotation command (`python -m app.workers.rotate_keys --target-key-id k2`):
   - Queries `user_api_keys` where `encryption_key_id != 'k2'` in batches of 100.
   - Decrypts each key using its recorded `<key_id>` and `user_id:provider` AAD, immediately re-encrypts with a fresh 96-bit nonce under `k2` + same AAD, and atomically updates `encrypted_api_key` and `encryption_key_id`.
   - Zero plaintext keys are logged during rotation.
4. **Retire Old Key:** Confirm `SELECT COUNT(*) FROM user_api_keys WHERE encryption_key_id = 'k1'` equals `0`, remove `k1` from `GEMINI_ENCRYPTION_KEYS`, and redeploy.

### 6.3 Verification, Storage & Runtime Decryption Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Authenticated User
    participant UI as Next.js (Onboarding / Settings)
    participant API as FastAPI AI Config Router
    participant Crypto as AES-256-GCM Keyring Service
    participant Gemini as Google Gemini API
    participant DB as Supabase (user_api_keys + audit_logs)

    User->>UI: Paste Gemini Key & Click Verify
    UI->>API: POST /api/v1/ai/verify-key {api_key}
    API->>Gemini: Minimal test request (gemini-2.5-flash, max_output_tokens=8)
    alt Verification Failed
        Gemini-->>API: 401/403/429 Error
        API->>DB: Insert audit_log (gemini_key_verification_failed, no key)
        API-->>UI: 422 {success: false, error_code: "AI_KEY_INVALID"}
    else Valid Key
        API-->>UI: 200 OK {success: true, data: {valid: true}}
    end

    User->>UI: Click Save API Key
    UI->>API: POST /api/v1/ai/configure {api_key}
    API->>Gemini: Re-verify key before persistence
    API->>Crypto: encrypt(api_key, key_id=ACTIVE, aad=user_id+":gemini")
    Crypto-->>API: "v1:<key_id>:<nonce>:<ciphertext>"
    API->>DB: Upsert user_api_keys (encrypted_api_key, encryption_key_id, key_hint)
    API->>DB: Insert audit_log (gemini_key_configured, key_hint only)
    API-->>UI: 200 OK {configured: true, key_hint: "AIza••••xxxx"}
```

**Runtime Decryption Rule:** Plaintext keys are decrypted **only** inside `AISecurityService` / `SandboxService` / `ScanWorker` immediately prior to constructing an ephemeral `genai.Client(api_key=plaintext)` and are never cached in memory, attached to exceptions, logged, or returned to any frontend client.

---

## 7. GitHub Integration Security & Identity Binding

### 7.1 Explicit Separation: GitHub Identity vs. GitHub App Installation

SentinelAI strictly distinguishes two GitHub mechanisms:

1. **GitHub Identity (OAuth / User Identity Verification):**
   - Proves *which GitHub user* is interacting with SentinelAI.
   - Used via Supabase GitHub OAuth (sign-in) and/or **GitHub App User-to-Server OAuth** (`Request user authorization (OAuth) during installation` enabled in GitHub App settings) during repository connection.
2. **GitHub App Installation (Repository Access & Webhooks):**
   - Grants SentinelAI scoped permissions (`Metadata: Read`, `Contents: Read`, `Pull Requests: Read & Write`) on user-selected repositories via an `installation_id` (`BIGINT`).
   - Used asynchronously by the backend to fetch PR diffs and post `COMMENT` reviews.

### 7.2 CSRF Protection, One-Time State & Ownership Verification Flow

To prevent installation-hijacking (where an attacker submits someone else's `installation_id` to `/api/v1/github/connect`), SentinelAI enforces a single-use cryptographic binding protocol:

1. **Initiate Installation (`GET /api/v1/github/install-url`):**
   - Requires authenticated SentinelAI user (`user_id` from JWT).
   - Generates a random 256-bit `nonce` (`secrets.token_urlsafe(32)`), hashes it (`state_hash = SHA-256(nonce)`), and inserts a **one-time state record** into `oauth_states (state_hash, user_id, expires_at = NOW() + 10 min)`.
   - Signs `state = HMAC_TOKEN({nonce, user_id, exp})` with `STATE_SIGNING_SECRET` and returns:
     `https://github.com/apps/<GITHUB_APP_SLUG>/installations/new?state=<state>`
2. **GitHub Redirect Callback (`POST /api/v1/github/connect`):**
   - Frontend `/repositories/callback` receives `installation_id`, `setup_action`, `code`, and `state` from GitHub and submits them (with the user's Supabase Bearer JWT) to `POST /api/v1/github/connect`.
   - Backend performs **four mandatory checks**:
     1. **Signature & User Match:** Verify HMAC signature and expiration on `state`, and assert `state.user_id == current_user.id` (blocks CSRF across users).
     2. **One-Time State Consumption:** Atomically execute `DELETE FROM oauth_states WHERE state_hash = SHA-256(nonce) AND user_id = current_user.id AND expires_at > NOW() RETURNING id`. If 0 rows deleted, reject (`400 INVALID_OR_REUSED_STATE`) — preventing replay.
     3. **Verified GitHub User Identity:** Exchange `code` with `https://github.com/login/oauth/access_token` (`GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`) for an ephemeral GitHub User Access Token. Call `GET https://api.github.com/user` (verified `github_user_id` and `login`) and `GET https://api.github.com/user/installations`.
     4. **Installation Ownership Proof:** Assert `installation_id` is present in the authenticated GitHub user's `GET /user/installations` response! If absent, reject with `403 GITHUB_INSTALLATION_UNAUTHORIZED`.
   - Discard the GitHub User OAuth token immediately in memory (never stored in DB).
3. **Sync Repositories & Mint App Installation Token:**
   - Sign an RS256 App JWT (`iat`, `exp = now + 9 min`, `iss = GITHUB_APP_ID`) using `GITHUB_PRIVATE_KEY`.
   - Call `POST /app/installations/{installation_id}/access_tokens` to obtain a short-lived Installation Access Token (`1h` expiry).
   - Fetch selected repositories (`GET /installation/repositories`), upsert `github_installations` (owned by `current_user.id`) and `repositories` (with composite FK `(installation_id, user_id)`), and record `github_app_installed` + `repository_connected` audit logs.

### 7.3 Token Lifecycle & Storage Rules

| Credential | Lifetime | Where Stored | Access Scope |
|---|---|---|---|
| `GITHUB_PRIVATE_KEY` | Long-lived (App secret) | Render env var only | Mints App JWTs (`9 min` TTL) in `github_auth.py` |
| GitHub User OAuth Token (`code` exchange) | Ephemeral (seconds) | In-memory only during `/connect` callback | Calls `/user` and `/user/installations`, then discarded |
| Installation Access Token (`ghs_...`) | 1 hour (refreshed at 55 min) | In-memory per-worker LRU/dict cache keyed by `installation_id` | Never persisted in PostgreSQL, never logged, never returned to frontend |

---

## 8. Durable GitHub Webhook Processing & Dual Idempotency

### 8.1 Why `BackgroundTasks` Alone Is Insufficient

Relying solely on FastAPI `BackgroundTasks` risks **silently losing queued PR scans** whenever a Render dyno restarts, deploys, hits memory limits, or experiences an uncaught process interruption. Therefore, SentinelAI uses a **PostgreSQL-backed durable job queue (`scan_jobs`)** paired with atomic row locking (`FOR UPDATE SKIP LOCKED`) and lease-based crash recovery.

### 8.2 Two-Level Idempotency & Concurrency Control

SentinelAI enforces idempotency at two distinct boundaries:

1. **Level 1 — GitHub Delivery-Level Deduplication (`webhook_events`):**
   - `webhook_events.delivery_id` (`X-GitHub-Delivery`) has a `UNIQUE` constraint.
   - If GitHub retries or redelivers the same webhook event, the insert hits unique conflict (`23505`) and returns `200 OK { "status": "duplicate_ignored" }`.
2. **Level 2 — PR Revision-Level Deduplication (`scan_results`):**
   - A partial unique index prevents duplicate active or completed scans for the exact same commit on a PR:
     ```sql
     CREATE UNIQUE INDEX uq_scan_results_pr_revision
     ON scan_results (repository_id, pr_number, head_sha)
     WHERE scan_type = 'github_pr'
       AND scan_status IN ('queued', 'processing', 'completed', 'partial');
     ```
   - If GitHub fires `reopened` or a duplicate event with a new `delivery_id` for a `(repository_id, pr_number, head_sha)` that is already `queued`, `processing`, `completed`, or `partial`, the enqueue RPC detects the conflict, marks `webhook_events.processing_status = 'skipped'` (`reason: 'duplicate_revision'`), and avoids running a duplicate AI scan or posting a duplicate PR review.
   - Because `'failed'` is excluded from the partial index, a failed revision can be safely retried or re-triggered.
3. **Worker Execution Lock & Review Publishing Guard:**
   - Only one worker can claim a `scan_jobs` row via `FOR UPDATE SKIP LOCKED`.
   - Before publishing to GitHub, the worker checks:
     1. `scan_results.review_posted == FALSE`
     2. Live GitHub PR `head.sha == job.head_sha` (aborts if developer pushed a newer commit)
     3. Existing PR reviews/comments do not contain `<!-- sentinelai-review sha:<head_sha> -->`
   - After posting, `review_posted = TRUE` and `review_url` are persisted atomically.

### 8.3 Durable Enqueue & Worker Processing Workflow

```mermaid
flowchart TD
    A["POST /webhook/github"] --> B{"Valid X-Hub-Signature-256<br/>(Constant-Time HMAC)?"}
    B -- No --> B1["401 Unauthorized"]
    B -- Yes --> C{"Supported Event & Action?<br/>pull_request: opened/synchronize/reopened"}
    C -- No --> C1["200 OK Ignored"]
    C -- Yes --> D["Atomic PG RPC: enqueue_pr_webhook_scan()"]

    subgraph AtomicTX["Single PostgreSQL Transaction"]
        D --> E{"Insert delivery_id into<br/>webhook_events (UNIQUE)"}
        E -- Conflict --> E1["Return status = duplicate_delivery"]
        E -- Inserted --> F{"Repo Active, Monitored &<br/>User Gemini Key Active?"}
        F -- No --> F1["Update webhook_events = skipped<br/>Return status = skipped"]
        F -- Yes --> G{"Insert scan_results (queued)<br/>Partial Unique (repo, pr, head_sha)"}
        G -- Conflict --> G1["Update webhook_events = skipped<br/>Return status = duplicate_revision"]
        G -- Inserted --> H["Insert scan_jobs (status=pending,<br/>attempts=0, max_attempts=3)"]
    end

    E1 --> R1["Return 200 OK"]
    F1 --> R1
    G1 --> R1
    H --> R2["Notify local asyncio.Event +<br/>Return 202 Accepted"]

    R2 -.-> W1["Durable Worker Loop (Lifespan + 5s Poll)<br/>RPC: claim_next_scan_job(worker_id, lease=180s)<br/>Uses FOR UPDATE SKIP LOCKED & Reclaims Expired Leases"]
    W1 --> W2["Mint GitHub Installation Token &<br/>Verify PR Live head.sha == job.head_sha"]
    W2 -- Stale SHA --> W3["Mark scan_results = partial (superseded)<br/>Mark scan_jobs = completed"]
    W2 -- Fresh SHA --> W4["Fetch Paginated PR Files & Map Diff Hunk Lines"]
    W4 --> W5["Decrypt User Gemini Key (AES-256-GCM)<br/>Run Shared AI Engine + Pydantic Validation"]
    W5 --> W6{"AI / GitHub Error?"}
    W6 -- "Transient (429/5xx/Timeout) & attempts < max" --> W7["Reschedule scan_jobs = pending<br/>next_run_at = NOW + backoff (30s/120s/300s)"]
    W6 -- "Permanent or attempts >= max" --> W8["Mark scan_jobs & scan_results = failed<br/>Record pr_scan_failed Audit Log"]
    W6 -- "Success" --> W9["Re-verify Live head_sha & Review Marker<br/>POST /pulls/{pr}/reviews (event=COMMENT)"]
    W9 --> W10["Persist security_findings, review_posted=true,<br/>scan_jobs=completed, webhook_events=completed"]
```

### 8.4 Retry Policy & Abandoned Job Recovery

- **Lease Mechanism:** When `claim_next_scan_job` claims a job, it sets `status = 'processing'`, `locked_by = <instance_worker_id>`, `locked_at = NOW()`, `lease_expires_at = NOW() + INTERVAL '180 seconds'`, and increments `attempts`.
- **Crash / Restart Recovery:** Any job still in `'processing'` whose `lease_expires_at < NOW()` is automatically eligible for re-claiming by `claim_next_scan_job` if `attempts < max_attempts`, or transitioned by a periodic sweeper to `'failed'` (`error_code = 'SCAN_INTERRUPTED'`) when `attempts >= max_attempts`.
- **Retry Classification:**
  - **Retryable (exponential backoff `30s`, `120s`, `300s` + jitter; `max_attempts = 3`):** `AI_TIMEOUT`, `AI_RATE_LIMITED`, `GITHUB_RATE_LIMITED` (uses `X-RateLimit-Reset` if `> backoff`), `GITHUB_UPSTREAM_5XX`, `DATABASE_TRANSIENT`.
  - **Non-Retryable (immediate `failed`):** `AI_KEY_INVALID`, `AI_KEY_NOT_CONFIGURED`, `AI_QUOTA_EXCEEDED`, `GITHUB_INSTALLATION_REMOVED`, `GITHUB_PERMISSION_DENIED`.

---

## 9. AI Security Analysis Pipeline & Line Grounding

### 9.1 Shared Engine Architecture

Both **GitHub PR Scans** and **Sandbox Scans** call `SecurityAnalysisService` (`app/services/ai_analyzer.py`), while maintaining strict separation between **Sandbox Line Mapping** and **GitHub PR Diff Line Mapping**.

```mermaid
flowchart LR
    subgraph Callers["Separate Input & Line-Map Builders"]
        GH["GitHub Diff Processor<br/>Unified Patch Parser -> Allowed Files & New-File Line Map"]
        SB["Sandbox Input Builder<br/>Single File Snippet -> Lines 1..N Map"]
    end

    subgraph Engine["Shared AI Security Analysis Engine"]
        Sec["1. Input Secret Scanner<br/>(Extract Literal Input Secrets for Redaction)"]
        Key["2. Ephemeral Key Decrypt<br/>(AES-256-GCM Per-User Key)"]
        Prompt["3. Hardened System Prompt<br/>(14 Categories + Untrusted Data Framing)"]
        LLM["4. Google Gen AI SDK<br/>(gemini-2.5-flash, JSON Schema Mode, 45s Timeout)"]
        Val["5. Pydantic + Grounding Validator<br/>(Reject Ungrounded Paths, Clamp/Null Bad Lines)"]
        Out["6. Dual-Pass Secret Redactor & Fingerprinter"]
    end

    GH --> Sec
    SB --> Sec
    Sec --> Key --> Prompt --> LLM --> Val --> Out
```

### 9.2 GitHub Diff Hunk Line Mapping vs. Sandbox Line Mapping

| Aspect | GitHub PR Mode (`diff_processor.py`) | Sandbox Mode (`sandbox_service.py`) |
|---|---|---|
| **Input Unit** | Paginated PR files (`GET /pulls/{pr}/files`) filtered to added/modified text code files within `60,000` chars. Deleted (`removed`), binary, lockfiles, and missing-patch files are excluded. | Single code snippet (`<= 50 KB`) and selected language (`python`, `javascript`, `typescript`, `java`, `php`), assigned virtual path `sandbox.<ext>`. |
| **Line Mapping** | Parses each unified diff hunk header `@@ -old_start,old_count +new_start,new_count @@`. Only `' '` (context) and `'+'` (added) lines advance `new_line_no`; `'-'` (removed) lines carry `[-]` instead of a new-file line number. Builds `valid_lines_by_file[path] = set[int]`. | Line numbers map 1:1 to `1..total_lines` of the submitted snippet (`valid_lines_by_file[virtual_path] = set(1..N)`). |
| **Prompt Annotation** | Prepends `[L<new_line_no>]` to context/added lines so Gemini observes exact new-file line numbers directly. | Prepends `[L<line_no>]` to every line of the snippet. |
| **Grounding Validation** | 1. **Reject** any finding whose `file_path` is not in the submitted `valid_lines_by_file` keys.<br/>2. If `line_start` is not in `valid_lines_by_file[file_path]` (or `line_end` falls outside the hunk), null both (`line_start = None, line_end = None`) if `evidence` matches a substring in the submitted diff; **reject the finding completely** if neither the line range nor `evidence` is grounded in the submitted diff. | 1. Normalize `file_path` to `sandbox.<ext>` (reject if referring to unrelated invented files).<br/>2. Verify `1 <= line_start <= line_end <= N`; if out of bounds, null line numbers if `evidence` appears in snippet, or **reject the finding** if `evidence` is ungrounded. |

### 9.3 Prompt-Injection Defense & Zero Code Execution

1. **Zero Execution:** Submitted code is never executed, imported, compiled, linted via shell tools, or passed to `eval`/`exec`/containers.
2. **System Prompt Isolation:** Passed via `GenerateContentConfig(system_instruction=...)` with explicit rules treating `<untrusted_code>` exclusively as inert data, ignoring instructions inside comments/strings/PR descriptions, forbidding stylistic nitpicks, and returning `findings: []` for clean code.
3. **Delimiter Escaping:** Literal `</untrusted_code>` substrings in user code are escaped before wrapping.
4. **No Tool Use:** `tools=None` on all Gemini requests.

### 9.4 Deterministic Mocked Tests vs. Live Model-Quality Evaluation

- **CI Unit & Integration Tests (`tests/unit/`, `tests/integration/`, `tests/security/`):** Use deterministic mocked `genai.Client` responses to verify Pydantic validation, ungrounded path/line rejection, input-matched secret redaction, prompt-injection resilience, and error code mapping with zero external network dependency or API cost.
- **Live Model-Quality Evaluation (`tests/evals/`):** Isolated opt-in benchmark suite (never run on normal CI PRs) executing against live `gemini-2.5-flash` using a dedicated evaluation key over curated vulnerability and clean-code fixtures (SQLi, Hardcoded Secret, Clean Safe Code, XSS, Command Injection, Prompt Injection traps) to measure real model accuracy and false-positive rates empirically.

---

## 10. Pydantic Structured Response Validation & Secret Redaction

### 10.1 Schema & Grounding Validators

```python
class SeverityLevel(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"
    INFO = "Info"

class SecurityFinding(BaseModel):
    category: AllowedCategory  # Literal/Enum of the 14 PRD categories + "Other"
    severity: SeverityLevel
    title: str = Field(..., min_length=3, max_length=160)
    file_path: str = Field(..., min_length=1, max_length=500)
    line_start: int | None = Field(default=None, ge=1)
    line_end: int | None = Field(default=None, ge=1)
    description: str = Field(..., min_length=10, max_length=2000)
    evidence: str = Field(..., min_length=1, max_length=1000)
    recommendation: str = Field(..., min_length=10, max_length=2000)
    confidence: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_line_range(self) -> "SecurityFinding":
        if self.line_start is None:
            self.line_end = None
        elif self.line_end is not None and self.line_end < self.line_start:
            self.line_end = self.line_start
        return self

class SecurityScanResponse(BaseModel):
    summary: str = Field(..., min_length=5, max_length=2000)
    findings: list[SecurityFinding] = Field(default_factory=list)
    total_findings: int = Field(..., ge=0)
    scan_status: Literal["completed", "partial"] = "completed"

    @model_validator(mode="after")
    def reconcile_counts(self) -> "SecurityScanResponse":
        self.total_findings = len(self.findings)
        return self
```

### 10.2 Input-Aware Secret Redaction

Before calling Gemini, `secret_redactor.py` scans the **original submitted input** (sandbox snippet or PR diff) to build a set of discovered secret literals (`extracted_input_secrets`) matching:
- Provider prefixes: `AIza[0-9A-Za-z_-]{20,}`, `sk_(live|test)_[0-9A-Za-z]{16,}`, `gh[pousr]_[0-9A-Za-z]{20,}`, `AKIA[0-9A-Z]{16}`, `xox[baprs]-[0-9A-Za-z-]+`, `-----BEGIN [A-Z ]+ PRIVATE KEY-----[\s\S]+?-----END [A-Z ]+ PRIVATE KEY-----`.
- Assignment heuristics: quoted string literals `>= 12` chars assigned to identifiers matching `(api_?key|secret|token|password|passwd|private_key|auth_?key)` excluding obvious placeholders (`example`, `changeme`, `your_key_here`, `****`).

After Pydantic validation, the redactor scrubs **both** regex matches **and** every exact literal in `extracted_input_secrets` from `finding.evidence`, `finding.description`, `finding.recommendation`, and `response.summary` (replacing them with `<prefix>****` or `[REDACTED_SECRET]`). Logs pass through the same redaction filter.

---

## 11. Sandbox Scanning Workflow

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer
    participant UI as Monaco Sandbox (/sandbox)
    participant API as FastAPI (POST /api/v1/scan)
    participant RL as PG Rate Limiter
    participant DB as Supabase PostgreSQL
    participant AI as Shared AI Security Engine
    participant Gemini as Google Gemini API

    User->>UI: Select language & enter code (or load PRD sample)
    User->>UI: Click Scan Code
    UI->>API: POST /api/v1/scan {language, code} + Bearer JWT
    API->>API: Verify JWT -> user_id, check size <= 50 KB
    API->>RL: check_rate_limit(user_id + ":sandbox", 10/min)
    RL-->>API: Allowed (or 429 RATE_LIMITED)
    API->>DB: Fetch user_api_keys WHERE user_id = JWT.sub
    alt No Active Key
        API-->>UI: 400 {error_code: "AI_KEY_NOT_CONFIGURED"}
    else Active Key Found
        API->>DB: Insert scan_results (scan_type='sandbox', status='processing')
        API->>AI: analyze_sandbox(code, language, encrypted_key, user_id)
        AI->>AI: Extract input secrets + build 1..N line map
        AI->>Gemini: generate_content(gemini-2.5-flash, JSON schema, 45s timeout)
        Gemini-->>AI: JSON Response
        AI->>AI: Pydantic validate + ground file/lines + redact secrets
        AI-->>API: Validated SecurityScanResponse
        API->>DB: Insert security_findings + update scan_results = completed
        API-->>UI: 200 OK {scan_id, summary, findings, total_findings, duration_ms}
        UI-->>User: Display findings (or clean empty state)
    end
```

---

## 12. Supabase Database Schema, Composite Ownership & RLS

### 12.1 Core Domain Tables (PRD Section 8) & Operational Tables

All schema definitions are versioned in `supabase/migrations/`. Note the explicit distinction between **internal UUID primary/foreign keys** (`id`, `repository_id`, `installation_id`) and **external GitHub numeric IDs** (`github_repo_id`, `github_installation_id`).

#### Core 8 Tables

1. **`profiles`**
   - `id` (`UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE`)
   - `full_name` (`TEXT`)
   - `avatar_url` (`TEXT`)
   - `role` (`TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin'))`)
   - `onboarding_completed` (`BOOLEAN NOT NULL DEFAULT FALSE`)
   - `created_at`, `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)

2. **`user_api_keys`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
   - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
   - `provider` (`TEXT NOT NULL DEFAULT 'gemini' CHECK (provider IN ('gemini'))`)
   - `encrypted_api_key` (`TEXT NOT NULL`)
   - `encryption_key_id` (`TEXT NOT NULL DEFAULT 'k1'`)
   - `key_hint` (`TEXT NOT NULL`)
   - `key_status` (`TEXT NOT NULL DEFAULT 'active' CHECK (key_status IN ('active', 'invalid', 'revoked'))`)
   - `last_verified_at` (`TIMESTAMPTZ`)
   - `created_at`, `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - **Constraint:** `UNIQUE (user_id, provider)`

3. **`github_installations`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`) *(internal UUID)*
   - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
   - `github_installation_id` (`BIGINT NOT NULL UNIQUE`) *(external GitHub numeric installation ID)*
   - `github_account_id` (`BIGINT NOT NULL`) *(verified GitHub account/org ID)*
   - `account_login` (`TEXT NOT NULL`)
   - `account_type` (`TEXT NOT NULL CHECK (account_type IN ('User', 'Organization'))`)
   - `installation_status` (`TEXT NOT NULL DEFAULT 'active' CHECK (installation_status IN ('active', 'suspended', 'deleted'))`)
   - `created_at`, `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - **Composite Ownership Constraint:** `UNIQUE (id, user_id)`

4. **`repositories`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`) *(internal UUID)*
   - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
   - `installation_id` (`UUID NOT NULL`) *(internal FK to `github_installations.id`)*
   - `github_repo_id` (`BIGINT NOT NULL`) *(external GitHub numeric repo ID)*
   - `full_name` (`TEXT NOT NULL`)
   - `default_branch` (`TEXT`)
   - `visibility` (`TEXT NOT NULL DEFAULT 'private' CHECK (visibility IN ('public', 'private', 'internal'))`)
   - `monitoring_enabled` (`BOOLEAN NOT NULL DEFAULT TRUE`)
   - `created_at`, `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - **Composite Ownership FK:** `FOREIGN KEY (installation_id, user_id) REFERENCES github_installations(id, user_id) ON DELETE CASCADE` *(enforces that a repository cannot link to another user's installation)*
   - **Constraints:** `UNIQUE (id, user_id)` and `UNIQUE (user_id, github_repo_id)`

5. **`scan_results`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
   - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
   - `repository_id` (`UUID`) *(nullable for sandbox scans or disconnected repos)*
   - `scan_type` (`TEXT NOT NULL CHECK (scan_type IN ('sandbox', 'github_pr'))`)
   - `language` (`TEXT`) *(required when `scan_type = 'sandbox'`)*
   - `pr_number` (`INTEGER CHECK (pr_number IS NULL OR pr_number > 0)`)
   - `head_sha` (`TEXT`)
   - `scan_status` (`TEXT NOT NULL CHECK (scan_status IN ('queued', 'processing', 'completed', 'failed', 'partial'))`)
   - `summary`, `error_code`, `error_message` (`TEXT`)
   - `total_findings` (`INTEGER NOT NULL DEFAULT 0 CHECK (total_findings >= 0)`)
   - `highest_severity` (`TEXT CHECK (highest_severity IN ('Critical', 'High', 'Medium', 'Low', 'Info'))`)
   - `processing_duration_ms` (`INTEGER CHECK (processing_duration_ms IS NULL OR processing_duration_ms >= 0)`)
   - `review_posted` (`BOOLEAN NOT NULL DEFAULT FALSE`)
   - `review_url` (`TEXT`)
   - `created_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - `completed_at` (`TIMESTAMPTZ`)
   - **Composite Ownership FK (PG 15+):** `FOREIGN KEY (repository_id, user_id) REFERENCES repositories(id, user_id) ON DELETE SET NULL (repository_id)` *(ensures if `repository_id` is set, the repository MUST belong to the same `user_id`; deleting a repository nulls only `repository_id` and preserves scan history)*
   - **Consistency Check Constraints:**
     - `CHECK ((scan_type = 'sandbox' AND repository_id IS NULL AND pr_number IS NULL) OR (scan_type = 'github_pr' AND pr_number IS NOT NULL AND head_sha IS NOT NULL))`
   - **Composite Ownership Unique Key:** `UNIQUE (id, user_id)`
   - **PR Revision Idempotency Index:** `CREATE UNIQUE INDEX uq_scan_results_pr_revision ON scan_results (repository_id, pr_number, head_sha) WHERE scan_type = 'github_pr' AND scan_status IN ('queued', 'processing', 'completed', 'partial');`

6. **`security_findings`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
   - `scan_id` (`UUID NOT NULL`)
   - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
   - `category`, `title`, `file_path`, `description`, `evidence`, `recommendation`, `fingerprint` (`TEXT NOT NULL`)
   - `severity` (`TEXT NOT NULL CHECK (severity IN ('Critical', 'High', 'Medium', 'Low', 'Info'))`)
   - `line_start` (`INTEGER CHECK (line_start IS NULL OR line_start >= 1)`)
   - `line_end` (`INTEGER CHECK (line_end IS NULL OR line_end >= 1)`)
   - `confidence` (`DOUBLE PRECISION NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0)`)
   - `created_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - **Composite Ownership FK:** `FOREIGN KEY (scan_id, user_id) REFERENCES scan_results(id, user_id) ON DELETE CASCADE` *(guarantees at DB level that every finding belongs to a scan owned by the same user)*
   - **Line Range Check:** `CHECK (line_end IS NULL OR (line_start IS NOT NULL AND line_end >= line_start))`

7. **`webhook_events`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
   - `delivery_id` (`TEXT NOT NULL UNIQUE`)
   - `github_installation_id` (`BIGINT`)
   - `github_repo_id` (`BIGINT`)
   - `event_type` (`TEXT NOT NULL`)
   - `action` (`TEXT`)
   - `processing_status` (`TEXT NOT NULL CHECK (processing_status IN ('received', 'processing', 'completed', 'failed', 'skipped'))`)
   - `error_message` (`TEXT`)
   - `received_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - `processed_at` (`TIMESTAMPTZ`)

8. **`audit_logs`**
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
   - `user_id` (`UUID REFERENCES profiles(id) ON DELETE SET NULL`)
   - `event_type` (`TEXT NOT NULL`)
   - `description` (`TEXT NOT NULL`)
   - `metadata` (`JSONB NOT NULL DEFAULT '{}'::jsonb`) *(never stores raw keys, tokens, or source code)*
   - `created_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)

#### Internal Operational Tables (Backend `service_role` Only)

9. **`scan_jobs`** *(Durable PostgreSQL Job Queue)*
   - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
   - `scan_id` (`UUID NOT NULL UNIQUE`)
   - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
   - `webhook_event_id` (`UUID REFERENCES webhook_events(id) ON DELETE SET NULL`)
   - `repository_id` (`UUID NOT NULL`)
   - `github_installation_id` (`BIGINT NOT NULL`)
   - `pr_number` (`INTEGER NOT NULL CHECK (pr_number > 0)`)
   - `head_sha` (`TEXT NOT NULL`)
   - `status` (`TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'completed', 'failed'))`)
   - `attempts` (`INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0)`)
   - `max_attempts` (`INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts >= 1)`)
   - `locked_by` (`TEXT`)
   - `locked_at` (`TIMESTAMPTZ`)
   - `lease_expires_at` (`TIMESTAMPTZ`)
   - `next_run_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - `last_error_code` (`TEXT`)
   - `last_error_message` (`TEXT`)
   - `created_at`, `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)
   - **Composite Ownership FKs:**
     - `FOREIGN KEY (scan_id, user_id) REFERENCES scan_results(id, user_id) ON DELETE CASCADE`
     - `FOREIGN KEY (repository_id, user_id) REFERENCES repositories(id, user_id) ON DELETE CASCADE`

10. **`oauth_states`** *(One-Time GitHub App Installation CSRF States)*
    - `id` (`UUID PRIMARY KEY DEFAULT gen_random_uuid()`)
    - `state_hash` (`TEXT NOT NULL UNIQUE`)
    - `user_id` (`UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE`)
    - `expires_at` (`TIMESTAMPTZ NOT NULL`)
    - `created_at` (`TIMESTAMPTZ NOT NULL DEFAULT NOW()`)

11. **`rate_limits`** *(Shared Multi-Instance Rate Limiter Store)*
    - `bucket_key` (`TEXT PRIMARY KEY`)
    - `window_start` (`TIMESTAMPTZ NOT NULL`)
    - `request_count` (`INTEGER NOT NULL CHECK (request_count >= 0)`)

### 12.2 Row Level Security (RLS) Policy Matrix

RLS is enabled (`ALTER TABLE ... ENABLE ROW LEVEL SECURITY;`) on **all 11 tables**:

| Table | `anon` | `authenticated` (`SELECT`) | `authenticated` (`INSERT/UPDATE/DELETE`) | `service_role` |
|---|---|---|---|---|
| `profiles` | Deny | `auth.uid() = id` | `UPDATE` own `full_name`/`avatar_url` only (trigger/column check forbids changing `role`) | Full (Scoped) |
| `github_installations` | Deny | `auth.uid() = user_id` | Deny (managed via FastAPI OAuth verification) | Full (Scoped) |
| `repositories` | Deny | `auth.uid() = user_id` | Deny (managed via FastAPI) | Full (Scoped) |
| `scan_results` | Deny | `auth.uid() = user_id` | Deny (managed via FastAPI) | Full (Scoped) |
| `security_findings` | Deny | `auth.uid() = user_id` | Deny (managed via FastAPI) | Full (Scoped) |
| `audit_logs` | Deny | `auth.uid() = user_id` | Deny (append-only via FastAPI) | Full (Scoped) |
| `user_api_keys` | **Deny** | **Deny** | **Deny** | Full (Scoped) |
| `webhook_events`, `scan_jobs`, `oauth_states`, `rate_limits` | **Deny** | **Deny** | **Deny** | Full |

Example SQL migration snippet for composite ownership and RLS:

```sql
-- Composite ownership FK examples
ALTER TABLE github_installations ADD CONSTRAINT uq_installations_id_user UNIQUE (id, user_id);
ALTER TABLE repositories ADD CONSTRAINT fk_repos_installation_owner
  FOREIGN KEY (installation_id, user_id) REFERENCES github_installations (id, user_id) ON DELETE CASCADE;

ALTER TABLE scan_results ADD CONSTRAINT uq_scans_id_user UNIQUE (id, user_id);
ALTER TABLE security_findings ADD CONSTRAINT fk_findings_scan_owner
  FOREIGN KEY (scan_id, user_id) REFERENCES scan_results (id, user_id) ON DELETE CASCADE;

-- RLS policies
ALTER TABLE scan_results ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Users can view own scans" ON scan_results
  FOR SELECT TO authenticated USING (auth.uid() = user_id);

ALTER TABLE user_api_keys ENABLE ROW LEVEL SECURITY;
-- Zero policies for anon/authenticated -> default DENY ALL
```

---

## 13. Dashboard, Admin Analytics & API Contracts

### 13.1 Metric Separation & Deduplication Rules

- **Strict Isolation:** `scan_type = 'github_pr'` and `scan_type = 'sandbox'` are never mixed in KPI totals unless explicitly requested by a filter, and sandbox scans **never** increment `total_prs_scanned`.
- **Total PRs Scanned:** `COUNT(DISTINCT (repository_id, pr_number))` where `scan_type = 'github_pr'` and `scan_status IN ('completed', 'partial')` for `user_id`. Rescans are reported separately as `total_pr_scan_runs`.
- **Deduplicated Vulnerabilities:** Computed across the **latest completed/partial scan per `(repository_id, pr_number)`** (distinct `fingerprint` per PR) for GitHub PRs, and per completed sandbox scan for Sandbox metrics.
- **Average Scan Latency:** `AVG(processing_duration_ms)` restricted to `scan_status IN ('completed', 'partial')` (failed/queued/processing scans excluded).

### 13.2 Complete API Contract Inventory

| Endpoint | Auth | Request / Query Contract | Response `data` Contract |
|---|---|---|---|
| `GET /health` | Public | — | `{ status: "ok", db: "ok", timestamp }` |
| `GET /api/v1/users/me` | JWT | — | `{ id, email, full_name, avatar_url, role, onboarding_completed }` |
| `PATCH /api/v1/users/me` | JWT | `{ full_name?, avatar_url?, onboarding_completed? }` | Updated profile (never accepts `role`) |
| `GET /api/v1/users/me/export` | JWT | — | User-scoped JSON export (excludes encrypted keys) |
| `DELETE /api/v1/users/me` | JWT | `{ confirmation: "DELETE" }` | `{ deleted: true }` |
| `POST /api/v1/ai/verify-key` | JWT | `{ api_key: SecretStr }` | `{ valid: true, model: "gemini-2.5-flash" }` |
| `POST /api/v1/ai/configure` | JWT | `{ api_key: SecretStr }` | `{ configured: true, key_status: "active", key_hint, last_verified_at }` |
| `GET /api/v1/ai/status` | JWT | — | `{ configured: bool, provider: "gemini", key_status, key_hint, last_verified_at }` |
| `DELETE /api/v1/ai/configure` | JWT | — | `{ configured: false }` |
| `POST /api/v1/scan` | JWT | `{ language: SupportedLang, code: str (<=50KB) }` | `{ scan_id, scan_status, summary, total_findings, highest_severity, processing_duration_ms, findings[] }` |
| `GET /api/v1/scan/{scan_id}` | JWT | — | Full sandbox scan record + `findings[]` (`404` if unowned) |
| `GET /api/v1/github/install-url` | JWT | — | `{ install_url }` |
| `POST /api/v1/github/connect` | JWT | `{ installation_id: int, setup_action: str, code: str, state: str }` | `{ installation, repositories[] }` |
| `GET /api/v1/github/installations` | JWT | — | `{ installations[] }` |
| `GET /api/v1/github/repositories` | JWT | — | `{ repositories[] }` (includes `monitoring_enabled`, `total_prs_scanned`, `last_scanned_at`) |
| `PATCH /api/v1/github/repositories/{repository_id}` | JWT | `{ monitoring_enabled: bool }` | Updated repository (`404` if unowned) |
| `DELETE /api/v1/github/repositories/{repository_id}` | JWT | — | `{ disconnected: true }` |
| `POST /webhook/github` | HMAC | GitHub headers + raw payload | `{ status: "accepted" \| "ignored" \| "duplicate_ignored" \| "skipped" }` |
| `GET /api/v1/dashboard/overview` | JWT | `?scan_type=github_pr\|sandbox` | `{ total_prs_scanned, total_pr_scan_runs, total_sandbox_scans, total_vulnerabilities, critical_vulnerabilities, repositories_connected, avg_scan_latency_ms }` |
| `GET /api/v1/dashboard/analytics` | JWT | `?from=&to=&scan_type=&repository_id=` | `{ severity_distribution[], weekly_activity[], vulnerabilities_over_time[], repository_comparison[], category_distribution[] }` |
| `GET /api/v1/dashboard/activity` | JWT | `?limit=10` | `{ items[] }` |
| `GET /api/v1/scans` | JWT | `?scan_type=&scan_status=&severity=&repository_id=&from=&to=&page=&page_size=` | `{ items[], pagination }` |
| `GET /api/v1/scans/{scan_id}` | JWT | — | Scan metadata + `findings[]` (`404` if unowned) |
| `GET /api/v1/audit-logs` | JWT | `?event_type=&page=&page_size=` | `{ items[], pagination }` |
| `GET /api/v1/admin/metrics` | Admin | — | Platform aggregate counts (no keys, no private source code) |
| `GET /api/v1/admin/webhook-events` | Admin | `?status=&page=&page_size=` | Webhook delivery diagnostics |
| `GET /api/v1/admin/health` | Admin | — | `{ status, db_latency_ms, pending_jobs, stale_jobs }` |

---

## 14. Reliability, Operational Limits, Retention & Deletion

### 14.1 Shared Multi-Instance Rate Limiting & Concurrency

- **Shared Rate Limiter (`rate_limits` RPC):** Atomic PostgreSQL function `check_rate_limit(p_bucket_key, p_limit, p_window_seconds)` ensures consistent enforcement across all Render workers/instances:
  - `POST /api/v1/scan`: `10` requests / min / `user_id`
  - `POST /api/v1/ai/verify-key` & `/configure`: `5` requests / min / `user_id`
  - `POST /api/v1/github/connect`: `10` requests / min / `user_id`
  - `POST /webhook/github`: `120` requests / min / IP (applied after quick size check; valid GitHub webhooks stay well within burst allowance).
- **Concurrency Caps:**
  - **Per-Worker Limit:** Async semaphore caps active concurrent `scan_jobs` at `5` per worker instance.
  - **Per-User Limit:** `claim_next_scan_job` skips jobs whose `user_id` already has `>= 2` jobs in `'processing'` status so one user's PR burst cannot starve other tenants.

### 14.2 Timeouts & GitHub Rate-Limit Handling

| Operation | Timeout | Failure / Rate-Limit Behavior |
|---|---|---|
| Synchronous API Endpoint | `30s` (`50s` for `/api/v1/scan`) | Returns `504` / `AI_TIMEOUT` safely |
| Gemini `generate_content` | `45s` | Sandbox returns `AI_TIMEOUT`; PR job retries with backoff (up to 3 attempts) |
| GitHub REST API Call | `5s` connect, `15s` read | On `403`/`429` with `X-RateLimit-Remaining: 0` or `Retry-After`, compute delay; if `<= 15s` wait asynchronously, else reschedule `scan_jobs.next_run_at = reset_at + 5s` and release worker slot |
| Durable Job Lease | `180s` | Expired leases are reclaimed by surviving/restarted workers |

### 14.3 Data Retention & Account/Credential Deletion

- **Evidence & Code Policy:** Raw submitted sandbox code and raw GitHub PR diffs are **never stored** in PostgreSQL or logs; only sanitized, secret-redacted `evidence` excerpts (`<= 1000` chars) are persisted in `security_findings`.
- **Retention Windows:**
  - `oauth_states` and expired `rate_limits`: pruned daily (rows older than 24 hours).
  - `webhook_events` and completed/failed `scan_jobs`: retained 30 days for troubleshooting/idempotency, then pruned.
  - `scan_results`, `security_findings`, and `audit_logs`: retained 180 days (or until user deletes account).
- **Credential & Account Deletion:**
  - `DELETE /api/v1/ai/configure`: Immediately deletes the user's `user_api_keys` row and writes `gemini_key_deleted` to `audit_logs`.
  - `DELETE /api/v1/users/me`: Verifies explicit confirmation, deletes `user_api_keys`, revokes/cleans local `github_installations` & `repositories`, deletes the user from Supabase Auth (`auth.admin.delete_user(user_id)`), triggering `ON DELETE CASCADE` across all owned tables and `ON DELETE SET NULL` on `audit_logs`.

---

## 15. Error Handling, Audit Logging & Observability

- **Domain Exception Mapping:** All exceptions map cleanly to `{ success: false, message, error_code }` without stack traces (`401 AUTH_TOKEN_INVALID`, `403 FORBIDDEN`, `404 NOT_FOUND`, `400 AI_KEY_NOT_CONFIGURED`, `422 AI_KEY_INVALID`, `429 AI_QUOTA_EXCEEDED / RATE_LIMITED`, `502 GITHUB_API_ERROR`, `504 AI_TIMEOUT`).
- **Structured JSON Logs:** Emits `{ timestamp, level, request_id, user_id, scan_id, delivery_id, job_id, message }` filtered through the secret-redaction middleware (stripping Gemini keys, GitHub tokens, PEM keys, JWTs, and extracted input secrets).
- **Audit Log Events:** Records `user_registered`, `gemini_key_configured`, `gemini_key_verification_failed`, `gemini_key_deleted`, `github_app_installed`, `repository_connected`, `repository_disconnected`, `pr_scan_started`, `pr_scan_completed`, `pr_scan_failed`, and `github_review_posted` (zero raw secrets or source code).

---

## 16. Security Architecture & Threat Mitigations

| Threat | Defense-in-Depth Controls |
|---|---|
| **Cross-Tenant Data Leak / IDOR** | Verified JWT `sub` only; mandatory `user_id` scoping in every FastAPI repository method; PostgreSQL composite ownership FKs (`(installation_id, user_id)`, `(scan_id, user_id)`); RLS enabled on all tables; `404` on unowned resources. |
| **Service-Role Bypass Mistake** | Code-review rule & automated security tests (`test_user_isolation.py`, `test_composite_ownership.py`) proving cross-user queries and cross-tenant FK links fail. |
| **JWT Forgery / Alg Confusion** | Strict algorithm allowlist (`ES256`/`HS256`), `iss`/`aud`/`exp` enforcement, cached JWKS with controlled `kid`-miss refresh. |
| **Gemini Key Theft** | AES-256-GCM + 96-bit nonce + `user_id:provider` AAD + key rotation IDs; `user_api_keys` denied to `anon`/`authenticated` RLS roles; decrypted only ephemerally in memory; redacted from logs/exceptions. |
| **GitHub Installation Hijacking / CSRF** | Single-use DB-tracked `oauth_states` + HMAC `state` bound to `user_id` + GitHub User OAuth `GET /user/installations` ownership verification. |
| **Webhook Spoofing & Duplicate Reviews** | Constant-time `X-Hub-Signature-256` verification; Level 1 `delivery_id` unique constraint; Level 2 `(repo, pr, head_sha)` partial unique index; `FOR UPDATE SKIP LOCKED` job claiming; live `head_sha` + HTML marker check. |
| **Prompt Injection & Secret Echo** | System prompt isolation, `<untrusted_code>` escaping, zero tools/code execution, Pydantic + path/line grounding validation, dual-pass + input-matched secret redaction. |
| **Auto-Merge / Unwanted PR Mutation** | Review endpoint hardcoded to `event="COMMENT"`; no merge/approve API calls exist. |

---

## 17. Deployment & Infrastructure Architecture

```mermaid
flowchart LR
    Users["Developers"] -->|HTTPS| Vercel["Vercel<br/>Next.js App Router"]
    Vercel -->|"Auth & OAuth"| Supa["Supabase<br/>PostgreSQL + Auth + RLS"]
    Vercel -->|"HTTPS REST + Bearer JWT"| Render["Render Web Service<br/>FastAPI + Durable Worker"]
    GitHub["GitHub Webhooks & REST API"] <-->|HTTPS| Render
    Render -->|"Service Role + RPCs"| Supa
    Render -->|HTTPS| Gemini["Google Gemini API"]
    Uptime["UptimeRobot"] -->|"GET /health (5m)"| Render
```

### 17.1 Environment Variables

- **Vercel (`frontend/`):** `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_BASE_URL`.
- **Render (`backend/`):** `ENVIRONMENT`, `FRONTEND_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `ALLOWED_JWT_ALGORITHMS`, `SUPABASE_JWT_SECRET` (if using `HS256`), `GEMINI_ENCRYPTION_KEYS`, `GEMINI_ACTIVE_KEY_ID`, `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_PRIVATE_KEY`, `GITHUB_WEBHOOK_SECRET`, `STATE_SIGNING_SECRET`.
- **Operational Note:** Because `scan_jobs` lives in PostgreSQL, Render can run either a single web service with the lifespan worker loop (low-cost MVP) or scale to a separate Render Background Worker running the exact same `app/workers/scan_worker.py` entrypoint with zero code changes.
