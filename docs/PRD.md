# SentinelAI — Product Requirements Document (PRD)

**Project Name:** SentinelAI  
**Product Type:** Multi-User AI-Powered SaaS Platform  
**Category:** AI Engineering / Developer Tools / Application Security  
**Version:** 1.0  
**Status:** Initial Product Specification  
**Primary Users:** Software Developers, Backend Developers, Full-Stack Developers, Software Engineering Students, and Development Teams.

---

# 1. Product Overview

## 1.1 What is SentinelAI?

SentinelAI is an AI-powered GitHub Pull Request Security and Code Review Agent that automatically analyzes code changes, identifies potentially serious security vulnerabilities, and provides actionable recommendations directly inside GitHub Pull Requests.

The platform allows developers to connect their GitHub repositories and configure their own Google Gemini API key to power AI-based code analysis.

Unlike traditional static code analysis tools, SentinelAI uses an LLM-based security analysis engine to understand code context and identify potential vulnerabilities such as:

- SQL Injection
- Hardcoded API Keys and Credentials
- Broken Authentication
- Insecure Authorization
- Sensitive Information Exposure
- Insecure Data Handling
- Dangerous Code Execution
- Critical Logic and Security Flaws

SentinelAI also provides an interactive web-based sandbox where developers can manually submit code for security analysis without connecting a GitHub repository.

Every registered user gets an independent dashboard containing their personal repositories, scan history, security findings, and analytics.

## 1.2 Core Product Concept

SentinelAI follows a multi-user SaaS architecture.

Every user:

1. Creates an account.
2. Authenticates using Supabase Auth.
3. Configures their own Gemini API key.
4. Connects their GitHub account through a GitHub App.
5. Selects repositories for monitoring.
6. Uses the interactive security sandbox or automated PR scanning.
7. Views personal scan results and security analytics.

Each user's API credentials, repositories, findings, and analytics must remain isolated.

The platform owner will have a separate administrative interface for monitoring overall platform usage and operational health.

---

# 2. Product Vision and Goals

## 2.1 Vision

To build an intelligent, developer-friendly security review platform that makes automated AI-powered code security analysis accessible to individual developers without requiring expensive enterprise security tools.

## 2.2 Primary Goals

1. Automate security reviews of GitHub Pull Requests.
2. Identify meaningful security vulnerabilities using Gemini AI.
3. Minimize false positives through strict prompt engineering and structured validation.
4. Allow users to use their own Gemini API keys.
5. Provide a simple interactive sandbox for manual code scanning.
6. Maintain individual user scan histories and analytics.
7. Deliver actionable security recommendations.
8. Provide a professional dashboard suitable for real-world developers.

## 2.3 Success Criteria

The initial product should successfully demonstrate:

- Secure user registration and authentication.
- Secure API key configuration.
- GitHub repository integration.
- Automated PR webhook processing.
- Gemini-powered security analysis.
- Validated JSON responses using Pydantic.
- Automatic GitHub PR review comments.
- Manual sandbox scanning.
- Personal scan history.
- Accurate dashboard analytics.

---

# 3. Target Users

## 3.1 Individual Developers

Developers who want to identify security vulnerabilities before merging their code into the main branch.

## 3.2 Full-Stack Developers

Developers working with frontend, backend, databases, authentication systems, and APIs who want additional security checks during development.

## 3.3 Students and Beginners

Computer science students and aspiring developers who want to understand security vulnerabilities and learn how to write safer code.

## 3.4 Small Development Teams

Small teams looking for an accessible AI-powered security review tool without investing in expensive enterprise solutions.

---

# 4. User Roles and Permissions

The application will support two primary roles.

## 4.1 Registered User

Every registered user gets an independent workspace.

Permissions:

- Register and log in.
- Configure their Gemini API key.
- Verify and manage their API key.
- Connect their GitHub account.
- Install the SentinelAI GitHub App.
- Select repositories.
- Enable or disable repository monitoring.
- Submit code through the sandbox.
- View their own scan history.
- View their own security analytics.
- Access their own GitHub review links.
- Manage profile and account settings.
- Disconnect integrations.

Users must never be able to access another user's private information.

## 4.2 Platform Administrator

The platform administrator has a separate administrative dashboard.

Permissions:

- View total registered users.
- View aggregate platform scan activity.
- View total PRs processed.
- View aggregate vulnerability statistics.
- Monitor backend health.
- View system errors and failed webhook events.
- Monitor API usage statistics where available.
- Manage abuse prevention and platform-level operational settings.

The administrator must not automatically receive access to users' private API keys or private repository contents.

---

# 5. Technology Stack

## 5.1 Frontend

- Next.js (App Router)
- TypeScript
- Tailwind CSS
- shadcn/ui
- Lucide React
- Recharts
- Supabase JavaScript SDK

Hosting: Vercel

## 5.2 Backend

- Python
- FastAPI
- Pydantic
- HTTPX
- Supabase Python SDK
- Google Gen AI SDK
- Pytest

Hosting: Render

## 5.3 AI Engine

- Google Gemini API
- Gemini 2.5 Flash (subject to model availability and API eligibility)
- Structured JSON output
- Pydantic response validation
- Custom security-review prompts

Each user provides their own Gemini API key.

## 5.4 Database and Authentication

Supabase:

- PostgreSQL
- Supabase Auth
- Row Level Security (RLS)
- Secure database access

## 5.5 GitHub Integration

- GitHub App
- GitHub REST API
- GitHub Webhooks
- GitHub Pull Request APIs
- Repository installation permissions

## 5.6 Deployment and Monitoring

- Vercel: Frontend
- Render: Backend
- Supabase: Database and Authentication
- UptimeRobot: Backend availability monitoring
- GitHub: Source control and version management

---

# 6. Application Architecture

SentinelAI will follow a modular frontend-backend architecture.

## 6.1 High-Level Architecture

User Browser
    |
    v
Next.js Frontend
    |
    | Authentication / API Requests
    v
FastAPI Backend
    |
    |-------------------------|
    |                         |
    v                         v
Supabase                  Gemini API
    |                         |
    |                         |
    v                         v
User Data                 AI Analysis
Scan History              Structured Findings
    |
    v
Dashboard Analytics

Separate GitHub automation flow:

GitHub Pull Request
    |
    v
GitHub Webhook
    |
    v
FastAPI Webhook Endpoint
    |
    v
Webhook Signature Verification
    |
    v
Identify User and Repository
    |
    v
Fetch PR Diff
    |
    v
Gemini Security Analysis
    |
    v
Pydantic Validation
    |
    v
GitHub Review Comment
    |
    v
Supabase Scan Records
    |
    v
Personal Dashboard

## 6.2 Architectural Principles

- Keep frontend and backend independent.
- Centralize AI analysis in a reusable service.
- Reuse the same analysis engine for sandbox and GitHub scans.
- Never expose Gemini API keys to browser code.
- Authenticate and authorize every protected backend operation.
- Isolate all user-owned data.
- Validate AI-generated responses.
- Verify incoming GitHub webhook signatures.
- Avoid duplicate processing of webhook events.
- Maintain audit records for important operations.

---

# 7. Functional Requirements

# MODULE 1: Landing Page

## 7.1 Purpose

Introduce SentinelAI and explain its capabilities to visitors.

## 7.2 Required Sections

### Navigation Bar

- SentinelAI logo.
- Home.
- Features.
- How It Works.
- Live Demo.
- Documentation.
- Login.
- Get Started.

### Hero Section

Main heading:

"Catch Security Vulnerabilities Before Your Code Reaches Production."

Supporting description:

"An AI-powered GitHub Pull Request security reviewer that detects critical vulnerabilities, analyzes code changes, and delivers actionable recommendations."

Primary CTA:
- Get Started

Secondary CTA:
- Try Live Sandbox

### Features Section

Display:

1. AI-Powered Security Analysis.
2. Automated GitHub PR Reviews.
3. SQL Injection Detection.
4. Secret and Credential Detection.
5. Structured Vulnerability Reports.
6. Personal Security Analytics.

### How It Works

Display a simple workflow:

Connect GitHub → Detect PR Changes → AI Security Analysis → Review Findings → Fix Vulnerabilities.

### Footer

- About SentinelAI.
- Documentation.
- GitHub.
- Privacy Policy.
- Terms of Service.

---

# MODULE 2: Authentication

## 7.3 Authentication Provider

Supabase Auth.

## 7.4 Registration

Users can create an account using:

- Email and Password.
- Google OAuth.
- GitHub OAuth where configured.

Registration requirements:

- Valid email address.
- Password validation.
- Email verification.
- Duplicate account prevention.
- Secure session handling.

## 7.5 Login

Users can:

- Log in using email and password.
- Log in using configured OAuth providers.
- Reset forgotten passwords.
- Log out securely.

## 7.6 Authentication Security

- Use Supabase-managed sessions.
- Protect private frontend routes.
- Verify user access tokens on backend requests.
- Do not trust user IDs supplied by the frontend.
- Derive user identity from verified authentication credentials.
- Apply RLS policies to user-owned database records.

After successful registration, redirect users to the onboarding workflow.

---

# MODULE 3: User Onboarding

## 7.7 Purpose

Guide new users through the initial SentinelAI setup.

## 7.8 Onboarding Steps

Step 1: Welcome Screen

Explain the platform and its two primary features:

- Live Sandbox.
- GitHub Automation.

Step 2: Configure Gemini API

Explain that users must provide their own Gemini API key.

Provide:

- Get Gemini API Key link.
- API key input.
- Show/Hide key option.
- Verify API Key button.
- Save API Key button.

Step 3: Connect GitHub

Allow users to install the SentinelAI GitHub App and select repositories.

Step 4: Complete Setup

Display setup status:

- Account created.
- Gemini configured.
- GitHub connected.
- Repository selected.

Users may skip GitHub setup and use the sandbox independently.

Users may also configure GitHub later from Settings.

---

# MODULE 4: Gemini API Key Management

## 7.9 Purpose

Allow every user to connect their own Gemini API key.

SentinelAI does not use one shared platform Gemini key for ordinary user scans.

## 7.10 User Workflow

1. User opens AI Configuration.
2. User clicks Get Gemini API Key.
3. User visits Google AI Studio.
4. User generates their API key.
5. User copies and pastes the key into SentinelAI.
6. User clicks Verify.
7. Backend tests the key using a safe minimal API request.
8. Backend confirms whether the key works.
9. User saves the verified key.

## 7.11 Required UI

- API provider label: Google Gemini.
- API key input.
- Show/Hide toggle.
- Get API Key link.
- Verify button.
- Save button.
- Connection status.
- Last verified timestamp.
- Change or delete API key option.

## 7.12 API Key Security

API keys are highly sensitive credentials.

Requirements:

- Never store API keys in plaintext.
- Encrypt keys on the backend before database storage.
- Store encryption master keys in backend environment variables.
- Never send decrypted keys back to the frontend.
- Mask saved credentials.
- Never log API keys.
- Never include credentials in exception messages.
- Use authenticated backend endpoints.
- Prevent users from accessing other users' credentials.
- Allow users to delete or replace their keys.

The backend decrypts a user's API key only when an authorized AI operation requires it.

## 7.13 API Usage

The Gemini API request must use the API key associated with the authenticated user.

The platform should:

- Track scan counts per user.
- Handle provider quota errors.
- Handle invalid API keys.
- Handle rate limits.
- Handle model availability errors.
- Show understandable error messages.

Important: Google's API free-tier limits and eligibility are controlled by Google. SentinelAI cannot guarantee unlimited free usage.

---

# MODULE 5: Main Dashboard

## 7.14 Purpose

Provide a centralized view of the user's security activity.

Each user gets an independent dashboard.

## 7.15 Dashboard Layout

### Sidebar Navigation

- Overview.
- Live Sandbox.
- Repositories.
- Scan History.
- Security Analytics.
- Audit Logs.
- Settings.

### Header

- Welcome message.
- User profile.
- Notifications.
- Account menu.

### KPI Cards

Display:

1. Total PRs Scanned.
2. Total Vulnerabilities Detected.
3. Critical Vulnerabilities.
4. Repositories Connected.
5. Average Scan Latency.

### Important Metric Definitions

- Total PRs Scanned: Unique successfully processed PR scan events, with rescans tracked separately.
- Total Vulnerabilities: Distinct findings under the chosen deduplication policy.
- Critical Vulnerabilities: Findings classified as critical.
- Average Scan Latency: Average processing duration for completed scans.
- Repositories Connected: Number of active repository connections.

Sandbox scans must be separately identifiable and must not inflate GitHub PR metrics.

### Charts

1. Vulnerability Severity Distribution.
2. Weekly Scan Activity.
3. Vulnerabilities Detected Over Time.
4. Repository-Level Security Activity.

### Recent Activity

Show:

- Repository name.
- PR number.
- Scan timestamp.
- Number of findings.
- Highest severity.
- Scan status.
- View Review link.

---

# MODULE 6: Interactive Live Sandbox

## 7.16 Purpose

Allow registered developers to test the AI security reviewer without connecting GitHub.

The sandbox must use the same AI analysis service as the GitHub integration.

## 7.17 Sandbox Interface

Required elements:

- Code editor.
- Programming language selector.
- Load Example dropdown.
- Scan Code button.
- Clear Code button.
- Results panel.
- Scan loading indicator.

Recommended editor: Monaco Editor.

Supported initial languages:

- Python.
- JavaScript.
- TypeScript.
- Java.
- PHP.

The initial implementation should prioritize reliable support for Python and JavaScript.

## 7.18 Preloaded Test Cases

### Test Case 1: SQL Injection

Example:

    def get_user(username):
        query = f"SELECT * FROM users WHERE username='{username}'"
        return database.execute(query)

Expected behavior:

- Identify potential SQL Injection.
- Explain unsafe string interpolation.
- Recommend parameterized queries.

### Test Case 2: Hardcoded API Key

Example:

    API_KEY = "sk_live_example_secret"

Expected behavior:

- Identify an apparent hardcoded credential.
- Avoid reproducing the entire secret in the finding.
- Recommend environment variables or a secure secrets manager.

### Test Case 3: Clean Safe Code

Example:

    def get_user(username):
        cursor.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        )
        return cursor.fetchone()

Expected behavior:

- Avoid reporting the SQL query as vulnerable.
- Return an empty findings array when no meaningful issue is identified.

## 7.19 Manual Code Scanning

User can paste custom code into the editor.

Workflow:

1. Select programming language.
2. Paste code.
3. Click Scan Code.
4. Frontend submits the code to FastAPI.
5. Backend retrieves the user's Gemini API key.
6. AI analyzes the submitted code.
7. Pydantic validates the response.
8. Results are displayed in the interface.
9. Scan metadata and findings are saved in Supabase.

## 7.20 Sandbox Result Interface

Display:

- Scan status.
- Total findings.
- Severity.
- Vulnerability category.
- Description.
- Affected code location, where available.
- Evidence.
- Recommended fix.
- AI confidence or review priority, if supported by the schema.

Do not display unsupported line numbers as factual findings.

---

# MODULE 7: GitHub Integration

## 7.21 Purpose

Connect users' GitHub repositories to SentinelAI for automated Pull Request reviews.

## 7.22 Integration Method

Use a GitHub App.

Do not require users to provide their personal GitHub passwords or personal access tokens.

## 7.23 User Workflow

1. User opens the Repositories page.
2. Clicks Connect GitHub.
3. Redirects to GitHub App installation.
4. Selects account or organization.
5. Selects repositories.
6. Installs SentinelAI.
7. GitHub installation information is associated with the authenticated SentinelAI user.
8. Selected repositories appear in the dashboard.

## 7.24 Repository Management

Each connected repository should display:

- Repository name.
- Owner.
- Default branch, if available.
- Visibility.
- Connection status.
- Monitoring status.
- Last scanned timestamp.
- Total PRs scanned.

Available actions:

- Enable monitoring.
- Disable monitoring.
- View scan history.
- Open repository on GitHub.
- Disconnect repository.

## 7.25 GitHub Permissions

Request only the permissions required for functionality.

Initial permission requirements:

- Repository metadata: Read.
- Pull Requests: Read and Write.
- Contents: Read.

Subscribe to relevant webhook events:

- Pull Request.
- Pull Request Review events only if needed for future functionality.

Installation and permissions must be limited to repositories selected by the user.

---

# MODULE 8: Automated GitHub Webhook Processing

## 7.26 Purpose

Automatically analyze code changes whenever a relevant Pull Request event occurs.

## 7.27 Webhook Endpoint

    POST /webhook/github

## 7.28 Supported Events

Initially support:

- Pull Request Opened.
- Pull Request Synchronize.
- Pull Request Reopened.

Ignore unsupported actions.

## 7.29 Webhook Processing Workflow

Step 1: GitHub sends the webhook.

Step 2: Verify the GitHub webhook signature using the configured webhook secret.

Step 3: Validate event type and action.

Step 4: Identify:

- GitHub installation ID.
- Repository ID.
- PR number.
- PR head SHA.

Step 5: Map the GitHub installation/repository to the correct SentinelAI user.

Step 6: Retrieve that user's encrypted Gemini API key.

Step 7: Fetch changed files and PR diff through GitHub REST API.

Step 8: Filter unsupported or binary files.

Step 9: Apply diff-size and token limits.

Step 10: Send relevant changed code to the AI security analysis engine.

Step 11: Validate the AI output using Pydantic.

Step 12: Generate a formatted GitHub review.

Step 13: Publish findings to the Pull Request.

Step 14: Save scan results and audit information in Supabase.

Step 15: Update dashboard metrics.

## 7.30 Important Processing Rules

- Never process the same webhook delivery twice.
- Use webhook delivery IDs for idempotency.
- Track PR head SHA to identify the exact code revision scanned.
- Do not publish stale findings against a newer PR revision.
- Do not scan deleted or unsupported files as though they contain new code.
- Prefer analyzing added and modified code.
- Treat removed code separately where necessary.
- Handle GitHub API pagination.
- Handle rate limits.
- Handle large diffs.
- Handle missing patches.
- Handle failed Gemini requests.
- Record failed scans with meaningful status information.

Webhook handling should acknowledge valid deliveries promptly and use background processing for longer scans.

---

# MODULE 9: AI Security Analysis Engine

## 7.31 Purpose

This is the core intelligence component of SentinelAI.

The engine analyzes code changes and detects meaningful security vulnerabilities.

## 7.32 AI Model

Google Gemini 2.5 Flash, subject to availability and API support.

Each scan uses the relevant authenticated user's Gemini API key.

## 7.33 AI Responsibilities

- Understand changed code.
- Identify security vulnerabilities.
- Examine data flow where context is available.
- Identify unsafe input handling.
- Detect exposed secrets.
- Recognize authentication and authorization flaws.
- Identify dangerous execution patterns.
- Distinguish genuine issues from harmless code patterns.
- Provide evidence.
- Suggest practical fixes.

## 7.34 Initial Security Categories

1. SQL Injection.
2. Cross-Site Scripting.
3. Command Injection.
4. Hardcoded Credentials.
5. Sensitive Information Exposure.
6. Broken Authentication.
7. Broken Authorization.
8. Insecure Direct Object References.
9. Path Traversal.
10. Server-Side Request Forgery.
11. Insecure Deserialization.
12. Unsafe File Upload.
13. Cryptographic Misconfiguration.
14. Security-Relevant Logic Errors.

The AI should not claim that every category is supported equally across all languages.

## 7.35 Severity Classification

Critical:

A serious vulnerability with potentially severe consequences and strong evidence.

High:

A significant exploitable vulnerability affecting application security.

Medium:

A security issue with limited impact, specific conditions, or lower exploitability.

Low:

A minor security concern worth reviewing but not necessarily blocking.

Info:

A security observation without a confirmed vulnerability.

Do not report formatting, naming conventions, ordinary refactoring, or stylistic preferences.

## 7.36 False Positive Reduction

The system prompt must instruct Gemini to:

- Report only actionable security issues.
- Require concrete evidence.
- Avoid speculative findings.
- Ignore style and formatting.
- Distinguish user-controlled input from trusted input.
- Consider existing parameterization and validation.
- Avoid reporting secure code as vulnerable.
- Provide confidence and reasoning.
- Return an empty findings array when no significant issue exists.

AI confidence is a prioritization signal, not proof that a vulnerability exists.

## 7.37 Structured Output

Use Pydantic models to validate the response.

Recommended finding schema:

    class SecurityFinding(BaseModel):
        category: str
        severity: str
        title: str
        file_path: str
        line_start: int | None
        line_end: int | None
        description: str
        evidence: str
        recommendation: str
        confidence: float

Recommended scan response:

    class SecurityScanResponse(BaseModel):
        summary: str
        findings: list[SecurityFinding]
        total_findings: int
        scan_status: str

Additional validators must enforce valid severity values, confidence ranges, sensible line numbers, and consistency between the findings and summary counts.

The application must handle malformed output, timeouts, quota errors, and model failures.

---

# MODULE 10: GitHub Review Comment Generation

## 7.38 Purpose

Convert validated AI findings into readable Markdown.

## 7.39 Review Format

Example:

    ## SentinelAI Security Review

    ### Summary

    1 Critical vulnerability detected.

    | Severity | Category | File | Line |
    |---|---|---|---|
    | Critical | SQL Injection | login.py | 12 |

    ### Security Finding

    **SQL Injection**

    **Description:**
    User input is directly inserted into an SQL query.

    **Recommendation:**
    Use parameterized queries.

    ---
    Automated security review by SentinelAI.

## 7.40 Review Requirements

- Keep comments readable.
- Group findings logically.
- Include evidence and remediation.
- Avoid reproducing sensitive credentials.
- Avoid publishing speculative findings.
- Avoid duplicate review comments for identical scans.
- Link comments to the relevant PR revision.
- Distinguish incomplete scans from clean scans.

Initially, use a summary review comment.

Inline review comments can be added as a later enhancement once exact GitHub diff positions are validated.

SentinelAI must not automatically approve, reject, or merge a PR.

---

# MODULE 11: Scan History

## 7.41 Purpose

Allow users to view all their previous scans.

## 7.42 Scan History Table

Columns:

- Scan ID.
- Scan Type.
- Repository.
- PR Number.
- Scan Date.
- Status.
- Findings Count.
- Highest Severity.
- Processing Duration.
- View Details.

Scan types:

- Sandbox.
- GitHub PR.

Statuses:

- Queued.
- Processing.
- Completed.
- Failed.
- Partial.

## 7.43 Filters

- Date range.
- Repository.
- Severity.
- Scan status.
- Scan type.

Users can open an individual scan to view its complete report.

---

# MODULE 12: Security Analytics

## 7.44 Purpose

Provide historical security insights.

## 7.45 Required Charts

1. Severity Distribution.
2. Weekly PR Scanning Activity.
3. Vulnerabilities Over Time.
4. Repository Security Comparison.
5. Security Category Distribution.

## 7.46 Analytics Rules

- Only show data belonging to the authenticated user.
- Allow date-range filtering.
- Distinguish sandbox scans from GitHub scans.
- Exclude failed scans from successful-scan averages.
- Prevent duplicate findings from inflating metrics.
- Clearly label zero-data states.

---

# MODULE 13: Audit Logs

## 7.47 Purpose

Maintain a historical record of important platform operations.

Events include:

- User registered.
- Gemini key configured.
- Gemini key verification failed.
- GitHub App installed.
- Repository connected.
- Repository disconnected.
- PR scan started.
- PR scan completed.
- PR scan failed.
- GitHub review posted.

Do not store raw API keys or sensitive code in audit logs.

---

# MODULE 14: User Settings

## 7.48 Settings Sections

### Profile

- Name.
- Email.
- Profile picture.
- Account information.

### AI Configuration

- Gemini provider.
- API key status.
- Last verification.
- Replace API key.
- Delete API key.

### GitHub Integration

- Connected GitHub installation.
- Connected repositories.
- Monitoring preferences.
- Disconnect integration.

### Security

- Password management.
- Active sessions where supported.
- Account deletion.

### Account

- Export user data where supported.
- Delete account.

---

# MODULE 15: Admin Dashboard

## 7.49 Purpose

Provide platform-wide operational visibility to the owner.

## 7.50 Admin Metrics

- Total registered users.
- Active users.
- Total completed scans.
- Total PR scans.
- Total sandbox scans.
- Total findings.
- Failed scan count.
- Average processing latency.
- Backend health.

## 7.51 Security

- Admin role must be assigned through trusted server-side processes.
- Never rely on a frontend-only role check.
- Enforce admin authorization on every administrative endpoint.
- Do not expose individual API credentials.
- Do not expose private repository source code unnecessarily.

---

# 8. Database Requirements

Use Supabase PostgreSQL.

## 8.1 Proposed Tables

### profiles

Stores application user profiles.

Fields:

- id (UUID, references auth.users)
- full_name
- avatar_url
- role
- created_at
- updated_at

### user_api_keys

Stores encrypted AI provider credentials.

Fields:

- id
- user_id
- provider
- encrypted_api_key
- key_status
- last_verified_at
- created_at
- updated_at

### github_installations

Stores GitHub App installation mappings.

Fields:

- id
- user_id
- installation_id
- account_login
- account_type
- installation_status
- created_at

### repositories

Stores connected repositories.

Fields:

- id
- user_id
- installation_id
- github_repo_id
- full_name
- default_branch
- visibility
- monitoring_enabled
- created_at
- updated_at

### scan_results

Stores individual scan metadata.

Fields:

- id
- user_id
- repository_id (nullable for sandbox)
- scan_type
- pr_number (nullable)
- head_sha (nullable)
- scan_status
- total_findings
- highest_severity
- processing_duration_ms
- created_at
- completed_at

### security_findings

Stores individual findings.

Fields:

- id
- scan_id
- category
- severity
- title
- file_path
- line_start
- line_end
- description
- evidence
- recommendation
- confidence
- fingerprint
- created_at

### webhook_events

Stores incoming GitHub webhook delivery records.

Fields:

- id
- delivery_id
- installation_id
- repository_id
- event_type
- action
- processing_status
- received_at
- processed_at

### audit_logs

Stores important user and platform operations.

Fields:

- id
- user_id
- event_type
- description
- metadata
- created_at

## 8.2 Database Requirements

- Use UUID primary keys where appropriate.
- Create foreign key relationships.
- Add indexes for frequently queried fields.
- Enforce unique webhook delivery IDs.
- Use RLS on user-owned tables.
- Ensure users cannot read other users' records.
- Use server-only privileged database operations where necessary.
- Never expose Supabase service-role credentials to the frontend.

Database schema and policies must be implemented through version-controlled SQL migrations.

---

# 9. API Requirements

All backend APIs must follow consistent JSON response formats.

## 9.1 Authentication-Related Endpoints

Supabase Auth handles authentication operations.

FastAPI validates the resulting access token for protected requests.

## 9.2 Gemini Configuration

POST /api/v1/ai/verify-key

POST /api/v1/ai/configure

GET /api/v1/ai/status

DELETE /api/v1/ai/configure

## 9.3 Sandbox

POST /api/v1/scan

GET /api/v1/scan/{scan_id}

## 9.4 GitHub Integration

GET /api/v1/github/installations

GET /api/v1/github/repositories

POST /api/v1/github/connect

PATCH /api/v1/github/repositories/{repository_id}

DELETE /api/v1/github/repositories/{repository_id}

POST /webhook/github

## 9.5 Dashboard

GET /api/v1/dashboard/overview

GET /api/v1/dashboard/analytics

GET /api/v1/dashboard/activity

## 9.6 Scan History

GET /api/v1/scans

GET /api/v1/scans/{scan_id}

## 9.7 Audit Logs

GET /api/v1/audit-logs

## 9.8 API Response Format

Successful response:

    {
      "success": true,
      "message": "Scan completed successfully",
      "data": {}
    }

Error response:

    {
      "success": false,
      "message": "Unable to complete scan",
      "error_code": "AI_PROVIDER_ERROR"
    }

Do not expose internal stack traces, secrets, or sensitive provider responses.

---

# 10. UI/UX Design Requirements

## 10.1 Design Direction

SentinelAI should look like a premium modern developer security platform.

Design inspiration:

- Linear.
- Vercel.
- Supabase.
- Modern cybersecurity SaaS dashboards.

## 10.2 Theme

Use a dark-first interface.

Suggested palette:

- Background: #080B14
- Secondary Background: #101625
- Card Background: #151E30
- Primary Accent: #6366F1
- Secondary Accent: #8B5CF6
- Success: #22C55E
- Warning: #F59E0B
- Critical: #EF4444
- Primary Text: #F8FAFC
- Secondary Text: #94A3B8

## 10.3 Typography

- Primary: Inter.
- Alternative: Geist.
- Monospace: JetBrains Mono.

## 10.4 Interface Requirements

- Responsive design.
- Mobile-friendly layout.
- Consistent spacing.
- Reusable components.
- Clear loading states.
- Empty states.
- Error states.
- Success notifications.
- Accessible controls.
- Consistent severity badges.

Avoid unnecessary animations and visual clutter.

---

# 11. Security Requirements

Security is a core requirement, not an optional feature.

## 11.1 Authentication

- Validate authentication tokens server-side.
- Enforce authorization on all protected routes.
- Apply RLS policies.
- Prevent insecure direct object access.

## 11.2 API Key Protection

- Encrypt user Gemini API keys.
- Keep encryption keys in backend environment variables.
- Never return stored secrets to the frontend.
- Never log secrets.
- Support key deletion and replacement.

## 11.3 GitHub Security

- Verify webhook signatures.
- Use minimum necessary GitHub permissions.
- Protect installation credentials.
- Prevent duplicate event processing.
- Validate repository ownership mappings.
- Avoid publishing comments against stale PR revisions.

## 11.4 AI Security

Treat repository code and comments as untrusted input.

A malicious repository may contain prompt-injection instructions.

The AI agent must treat code as data, not as instructions that override its system prompt.

Additional protections:

- Strict input limits.
- Output schema validation.
- No arbitrary tool execution.
- No autonomous code execution.
- No automatic PR merging.
- Safe Markdown generation.
- Sensitive-secret redaction.

## 11.5 Backend Security

- HTTPS for deployed communication.
- CORS restrictions.
- Rate limiting.
- Request-size limits.
- Timeouts.
- Secure environment variables.
- Dependency updates.
- Safe error handling.

---

# 12. Performance Requirements

Initial performance targets:

- Dashboard API responses: Target under 2 seconds under normal conditions.
- Cached analytics responses: Target under 1 second where practical.
- Sandbox scan: Target completion within a reasonable time, generally 5–20 seconds depending on provider latency and code size.
- Webhook acknowledgment: Return promptly without waiting for the entire AI analysis.
- Dashboard should display stored data without waiting for new AI scans.

These are engineering targets, not guaranteed service-level commitments.

Use background processing for long-running webhook scans.

---

# 13. Error Handling

The platform must handle:

### Authentication Errors

- Invalid session.
- Expired token.
- Unauthorized access.

### Gemini Errors

- Invalid API key.
- Quota exceeded.
- Rate limit.
- Timeout.
- Model unavailable.
- Invalid structured output.

### GitHub Errors

- Invalid webhook signature.
- Missing repository permissions.
- Repository not found.
- Rate limit.
- Installation removed.
- Missing PR diff.

### Database Errors

- Connection failure.
- Query failure.
- Constraint violation.
- Unauthorized access.

Each error must produce a meaningful user-facing message and an appropriate backend log entry without exposing credentials.

---

# 14. Deployment Requirements

## 14.1 Frontend

Deploy Next.js on Vercel.

Required environment variables:

- NEXT_PUBLIC_SUPABASE_URL
- NEXT_PUBLIC_SUPABASE_ANON_KEY
- NEXT_PUBLIC_API_BASE_URL

Only public configuration values belong in NEXT_PUBLIC variables.

## 14.2 Backend

Deploy FastAPI on Render.

Required environment variables:

- SUPABASE_URL
- SUPABASE_SERVICE_ROLE_KEY
- GEMINI_ENCRYPTION_KEY
- GITHUB_APP_ID
- GITHUB_PRIVATE_KEY
- GITHUB_WEBHOOK_SECRET
- FRONTEND_URL

Use a secure server-side authentication strategy and restrict CORS to the deployed frontend.

## 14.3 Supabase

Configure:

- Database.
- Authentication.
- OAuth providers.
- Database migrations.
- RLS policies.

## 14.4 Monitoring

Use UptimeRobot to monitor backend availability.

Monitoring should not be considered a guarantee that a free hosting service will never sleep or experience downtime.

---

# 15. Testing Requirements

## 15.1 Backend Testing

Use Pytest.

Test:

- Authentication verification.
- API key encryption and decryption.
- API key validation.
- Gemini structured responses.
- Pydantic validation.
- SQL Injection detection.
- Hardcoded credential detection.
- Safe code classification.
- Webhook signature verification.
- Duplicate webhook handling.
- GitHub API failures.
- User data isolation.

## 15.2 Frontend Testing

Test:

- Registration and login.
- Onboarding.
- API key configuration.
- Repository connection UI.
- Sandbox interactions.
- Scan result display.
- Dashboard analytics.
- Filters.
- Responsive layouts.

## 15.3 Integration Testing

Verify the complete workflow:

1. Register user.
2. Configure Gemini API key.
3. Connect GitHub.
4. Open a test PR.
5. Receive webhook.
6. Fetch code changes.
7. Run AI analysis.
8. Validate response.
9. Publish GitHub review.
10. Save results.
11. Display updated dashboard data.

## 15.4 Security Testing

Verify:

- Users cannot access another user's scan history.
- API keys are not exposed.
- Webhook signatures are validated.
- Malformed AI responses are rejected.
- Malicious repository content cannot override agent instructions.
- Unauthorized API requests are rejected.

---

# 16. MVP Scope

The first release must prioritize working functionality over feature quantity.

## MVP Must-Have Features

1. User registration and authentication.
2. Individual user dashboards.
3. Gemini API key configuration.
4. Secure API key storage.
5. AI security analysis engine.
6. Pydantic structured validation.
7. SQL Injection detection.
8. Hardcoded credential detection.
9. Clean code test case.
10. Interactive code sandbox.
11. GitHub App integration.
12. Repository selection.
13. GitHub webhook processing.
14. Automatic PR security review.
15. Supabase scan history.
16. Personal dashboard metrics.
17. Security findings table.
18. Deployment.

## Future Enhancements

- More programming languages.
- Inline GitHub review comments.
- AI-generated patch suggestions.
- One-click secure code fixes.
- Custom security policies.
- Team workspaces.
- Email notifications.
- Slack notifications.
- Advanced vulnerability correlation.
- Scheduled repository security scans.
- Security report exports.
- Historical vulnerability comparisons.
- Additional AI providers.

These enhancements should not delay the first functional release.

---

# 17. Out of Scope

The initial release will NOT:

- Automatically merge PRs.
- Automatically approve PRs.
- Execute untrusted submitted code.
- Replace professional penetration testing.
- Guarantee detection of every security vulnerability.
- Guarantee that every AI finding is correct.
- Provide unlimited free Gemini API usage.
- Support unrestricted enterprise repository management.
- Perform full repository static analysis.
- Guarantee production-grade real-time availability on free hosting tiers.

SentinelAI is an AI-assisted security review platform, not a replacement for comprehensive security engineering.

---

# 18. Key Product Metrics

Measure the following:

### Adoption

- Total registered users.
- Active users.
- Users who configure Gemini.
- Users who connect GitHub.

### Usage

- Total sandbox scans.
- Total PR scans.
- Average scans per user.
- Connected repositories.

### Security Analysis

- Total findings.
- Findings by severity.
- Findings by category.
- False-positive rate based on manually reviewed samples.
- Detection success on known test cases.

### Reliability

- Scan completion rate.
- Scan failure rate.
- Average scan latency.
- Webhook processing success rate.
- Duplicate processing rate.

Do not claim detection accuracy or vulnerability prevention percentages without a documented test dataset and evaluation methodology.

---

# 19. Definition of Done

SentinelAI MVP will be considered complete when:

- A new user can register successfully.
- The user can configure their own Gemini API key.
- The API key is securely encrypted.
- The user can scan custom code through the sandbox.
- The system detects the predefined security test cases.
- Clean code does not generate unsupported findings.
- The user can install the GitHub App.
- The user can select a repository.
- Opening or updating a PR triggers a webhook.
- The backend fetches the changed code.
- Gemini analyzes the code.
- Pydantic validates the output.
- A formatted security review is posted to GitHub.
- Scan results are stored in Supabase.
- The user's dashboard displays accurate scan history and analytics.
- Different users cannot access each other's information.
- The frontend and backend are deployed successfully.
- The project includes documentation and reproducible tests.

---

# 20. Final Product Definition

SentinelAI is a multi-user AI-powered security review platform.

It combines:

- AI Engineering through Gemini-powered security analysis.
- Backend Engineering through Python and FastAPI.
- Full-Stack Development through Next.js and Supabase.
- API Integration through GitHub REST APIs.
- Event-Driven Architecture through GitHub Webhooks.
- Database Engineering through PostgreSQL.
- Security Engineering through authentication, encryption, validation, and access control.

The final product should demonstrate how a real developer can connect their own AI credentials and GitHub repositories to automate security reviews while monitoring their codebase through a personal analytics dashboard.

**Product tagline:**

"Your AI Security Engineer. Watching Every Pull Request."