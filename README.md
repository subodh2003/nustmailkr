# NustMail

NustMail is a free-first, multi-user job-search workspace. Each user has a private account for their profile, saved job boards, applications, recruiter research, email drafts, Gmail connection and history. Public job listings are shared catalogue data; personal data is account-scoped.

## Product rules

- Launch is Free-only. Premium and payments are future scope and are not enabled.
- There are no mandatory paid API keys for users.
- No central OpenAI key is configured. Drafts currently use deterministic templates; shared cloud AI is disabled until a provider's free terms, quotas and hard-stop behavior are verified.
- No paid fallback, surprise billing, silent upgrade or automatic paid service is allowed.
- Initial Free plan caps: 50 active applications, 10 saved public job boards, 5 Gmail sends per account per UTC day, 25 MiB cumulative resume attachments per account (5 MiB maximum per file). These caps are visible and enforced server-side; closed/rejected applications no longer count as active. Caps can be revised only with clear notice and still do not trigger payments.
- Usage limits must be visible and enforced by stopping the affected feature at the configured cap. If a provider quota is exhausted, the feature pauses; template-based drafting remains available.
- Each user connects their own Gmail account. Sending requires an approved draft, verified recipient and uploaded PDF.
- Never launch production while the Privacy Policy and Terms of Service remain marked DRAFT.

## Architecture

- Frontend: React, TypeScript and Firebase Authentication (email/password, verification and reset).
- Backend: FastAPI, SQLAlchemy, PostgreSQL/SQLite and Alembic.
- Auth: Firebase ID tokens verified by Firebase Admin. API routes require a verified email and active account.
- Data: owner_id scopes profiles, saved boards, company research, contacts, drafts, applications, Gmail accounts and related histories. Public job listings are shared.
- Gmail: user-specific OAuth state, encrypted tokens, message-metadata-only reply sync and user-scoped sent/reply history. Users can disconnect Gmail; local tokens are removed even if Google revocation needs manual completion.
- Daily discovery: GitHub Actions calls protected maintenance endpoints using a separate server-side secret. It is never sent to browser clients.
- Hosting target: Render Free frontend/API + Neon Free PostgreSQL. This is a demo/low-traffic target with sleep, quota, availability and retention limitations—not a production uptime guarantee.

## Authentication setup

Create a Firebase project on the no-cost Spark plan. In Firebase Authentication, enable Email/Password sign-in and email verification. Configure the authorised domains for the final frontend URL.

Frontend build-time variables (public Firebase web app configuration):
- VITE_FIREBASE_API_KEY
- VITE_FIREBASE_AUTH_DOMAIN
- VITE_FIREBASE_PROJECT_ID
- VITE_FIREBASE_APP_ID
- VITE_TERMS_VERSION
- VITE_PRIVACY_VERSION

Backend environment:
- FIREBASE_PROJECT_ID
- FIREBASE_SERVICE_ACCOUNT_JSON (private service-account JSON; never commit or expose it)
- TERMS_VERSION and PRIVACY_VERSION (must match frontend values and final published documents)
- FREE_DAILY_EMAIL_LIMIT (initial Free cap: 5 per account per UTC day)
- FREE_SAVED_BOARD_LIMIT (initial Free cap: 10 saved job boards per account)
- FREE_ACTIVE_APPLICATION_LIMIT (initial Free cap: 50 active applications per account)
- FREE_ACCOUNT_RESUME_STORAGE_LIMIT_BYTES (initial Free cap: 25 MiB cumulative PDF attachments per account)
- APP_ACCESS_TOKEN (server-side scheduler secret only)
- DATABASE_URL
- APP_SECRET_KEY and TOKEN_ENCRYPTION_KEY for Gmail OAuth state and token encryption
- GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI

Do not paste secrets in chat or commit them. Set them in provider dashboards. Production startup refuses to start while legal version variables are still draft or Firebase service credentials are missing. Account registration remains disabled in the frontend until non-draft policy versions are configured.

## Legal documents and India launch gate

See [the internal India launch compliance review](docs/legal/india-launch-compliance-review.md) for the current statutory checks, pending classification questions and launch blockers.

The documents under docs/legal/ and frontend/public/legal/ are working drafts, not legal advice or effective policies. Public-facing drafts use the NustMail service identity and do not publish the individual operator's personal name or residential address. The proposed support/privacy mailbox is nustmail.support@gmail.com; it must be created, secured and monitored before launch.

Do not treat a brand name and email address as a substitute for any mandatory disclosure. Before public launch, obtain Indian-law review of whether the actual service falls within the Consumer Protection (E-Commerce) Rules, 2020 (including the 2026 amendment effective 1 January 2027), the IT Act / SPDI Rules during the DPDP transition, or the IT Intermediary Rules. If a rule applies and requires a legal name, principal geographic address, named grievance officer or other particulars, meet it through a lawful operating arrangement before launch. Never invent an address, officer or entity. Do not expose the operator's home address as a workaround.

DPDP commencement is phased by the 13 November 2025 notifications. The main provisions in sections 3–17 and Rules 3, 5–16, 22 and 23 are scheduled for the 18-month stage (around 13 May 2027); the one-year stage is limited to the provisions specified in the commencement notifications. Re-check the Gazette for any later amendment before launch. Until then, assess any applicable existing IT Act / SPDI and intermediary obligations separately.

Also confirm actual providers, data locations, data retention/deletion, security controls, grievance handling, public mailbox readiness and policy wording. Only after legal review and factual sign-off should final documents be published and matching non-draft version identifiers configured on frontend and backend. Registration and production launch must remain disabled while these checks are incomplete.

## Data migration and legacy records

Migration 0005_saas_accounts adds tenant ownership and account-consent fields. Existing personal records are tagged legacy (the previous profile remains under the unregistered local owner) and are not assigned to newly registered accounts. They should be exported or intentionally migrated by the owner after verifying identity; never expose old personal data to a new user.

## Free-only behavior

- No owner-paid OpenAI dependency exists in this code path.
- Email drafts are generated locally from the user's saved profile and company research using a template.
- Gmail sends use the user's own connected Gmail account; Google applies its account/project quotas.
- Cloud AI remains unavailable until a free provider is selected and per-account plus global usage counters are implemented. AI limits default to zero (disabled).
- Do not configure a paid plan or billing profile without explicit owner approval.

## Local development

1. Copy .env.example to .env.
2. Start PostgreSQL with docker compose up -d db, or use DATABASE_URL=sqlite:///./jobs.db.
3. Install and migrate backend:

    python -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]"
    export PYTHONPATH=backend
    alembic upgrade head
    uvicorn app.main:app --app-dir backend --reload

4. Configure Firebase web variables in frontend/.env.local (copy frontend/.env.example).
5. Run the frontend with npm install and npm run dev.

## Job-board discovery

The app imports public listings from Greenhouse, Lever and Ashby. Saved boards belong to the account that registered them; job listings themselves are shared catalogue records. Daily refresh is scheduled at 09:00 India time after the workflow is enabled on the repository's default branch. Only public job-board data is fetched; unknown eligibility remains unclear until a person reviews the original listing.

## Gmail

Gmail OAuth asks for gmail.send, gmail.readonly, openid and email. Tokens are Fernet-encrypted and attached to an account owner. Sending is explicit and manual. For Google OAuth External + Testing apps, Gmail scope refresh tokens can expire after seven days; production use requires Google's applicable verification. A request timeout can leave a draft in Sending to avoid accidental duplicate messages—check Gmail before recovery.

## Checks

    ruff check backend
    alembic upgrade head
    pytest
    cd frontend && npm install && npm audit --audit-level=high && npm run build
