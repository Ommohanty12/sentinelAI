# SentinelAI

**"Your AI Security Engineer. Watching Every Pull Request."**

SentinelAI is a multi-user AI-powered GitHub Pull Request Security & Code Review SaaS platform built with **Next.js (App Router)**, **FastAPI**, **Supabase (PostgreSQL + Auth + RLS)**, **Google Gemini API (BYOK)**, and **GitHub Apps**.

## Documentation

- [Product Requirements Document](docs/PRD.md)
- [System Architecture Specification](docs/SYSTEM_ARCHITECTURE.md)
- [Project Structure & Module Responsibilities](docs/PROJECT_STRUCTURE.md)
- [Phased Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)

---

## Local Development

### 1. Supabase Database & Auth Setup

1. Create a Supabase project and apply all SQL migrations in `supabase/migrations/` in numeric order (`0001` through `0006`):
   - `0001_initial_schema.sql`
   - `0002_composite_ownership_and_indexes.sql`
   - `0003_rls_policies.sql`
   - `0004_auth_triggers.sql`
   - `0005_durable_jobs_and_rpcs.sql`
   - `0006_oauth_states_and_rate_limits.sql`
2. Enable **Email/Password** (with email confirmation), **Google OAuth**, and **GitHub OAuth** in Supabase Auth.
3. Add redirect URLs:
   - Local: `http://localhost:3000/auth/callback`
   - Production: `https://<your-vercel-domain>/auth/callback`

### 2. Backend (`backend/`)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

Generate a 256-bit base64url AES-256-GCM encryption key:

```bash
python -c "import base64, os; print(base64.urlsafe_b64encode(os.urandom(32)).rstrip(b'=').decode())"
```

Run the API server (includes the embedded PostgreSQL-backed durable worker):

```bash
uvicorn app.main:app --reload --port 8000
```

Run backend verification suites:

```bash
ruff format --check app tests
ruff check app tests
mypy app
pytest -m "not evals" -v
```

Optional live Gemini benchmark (requires dedicated test API key):

```bash
RUN_LIVE_AI_EVALS=1 EVAL_GEMINI_API_KEY="AIza..." pytest -m evals -v
```

### 3. Frontend (`frontend/`)

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Run frontend checks:

```bash
npx tsc --noEmit
npm run lint
npm run build
```

---

## GitHub App Configuration

Configure the SentinelAI GitHub App with least-privilege scopes:

- **Callback URL & Setup URL:** `https://<your-vercel-domain>/repositories/callback`
- **Request user authorization (OAuth) during installation:** Enabled
- **Webhook URL:** `https://<your-render-backend-domain>/webhook/github`
- **Webhook Secret:** Matches `GITHUB_WEBHOOK_SECRET` on Render
- **Repository Permissions:**
  - Metadata: Read-only
  - Contents: Read-only
  - Pull requests: Read and write
- **Subscribed Events:**
  - `Pull request`
  - `Installation`
  - `Installation repositories`

---

## Production Deployment & Maintenance

1. **Render (`backend/`):**
   - Deploy from `backend/` (or using `backend/Dockerfile`), start command:
     `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
   - Configure all server secrets (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `ALLOWED_JWT_ALGORITHMS`, `GEMINI_ENCRYPTION_KEYS`, `GEMINI_ACTIVE_KEY_ID`, `GITHUB_APP_ID`, `GITHUB_APP_SLUG`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_PRIVATE_KEY`, `GITHUB_WEBHOOK_SECRET`, `STATE_SIGNING_SECRET`, `FRONTEND_URL`).
2. **Vercel (`frontend/`):**
   - Set Root Directory to `frontend` and configure only public variables (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_BASE_URL`).
3. **UptimeRobot Monitoring:**
   - Monitor `GET https://<your-render-backend-domain>/health` every 5 minutes.
4. **Operational Workers:**
   - Key rotation: `python -m app.workers.rotate_keys --target-key-id k2`
   - Retention cleanup: `python -m app.workers.cleanup`
