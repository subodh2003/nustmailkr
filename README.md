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
- Never launch public registration while the Privacy Policy and Terms of Service remain marked DRAFT.

## Architecture

- Frontend: React, TypeScript and Firebase Authentication (email/password, verification and reset).
- Backend: FastAPI, SQLAlchemy, PostgreSQL/SQLite and Alembic.
- Auth: Firebase ID tokens verified by Firebase Admin. API routes require a verified email and active account.
- Data: owner_id scopes profiles, saved boards, company research, contacts, drafts, applications, Gmail accounts and related histories. Public job listings are shared.
- Gmail: user-specific OAuth state, encrypted tokens, message-metadata-only reply sync and user-scoped sent/reply history. Users can disconnect Gmail; local tokens are removed even if Google revocation needs manual completion.
- Daily discovery: GitHub Actions calls protected maintenance endpoints using a separate server-side secret. It is never sent to browser clients.
- Hosting target: Render Free frontend/API + Neon Free PostgreSQL. This is a private preview/low-traffic target with sleep, quota, availability and retention limitations—not a production uptime guarantee.

## Private preview deployment

Use `render-preview.yaml` in Render's **New > Blueprint** flow and select the `dev` branch. This is deliberately separate from the production `render.yaml`.

- The frontend is hosted as a free static site; the API is a Free web service; the database is a separate Neon Free PostgreSQL project. Choose the Singapore region for the Render API and Neon database when available.
- The API requires Firebase Admin credentials, a persistent PostgreSQL URL and `PREVIEW_ALLOWED_UIDS`. Only exact Firebase UIDs in that server-side allowlist can access private API routes. Empty allowlists fail startup. API docs are disabled in preview.
- Public hosted sign-up is disabled and both legal versions remain `draft`. Gmail sends are disabled. No daily system scheduler token is configured.
- To create the owner test account, use the local frontend only: set `VITE_PREVIEW_SIGNUP_ENABLED=true` in your uncommitted `frontend/.env.local`, create an account, verify the email, and copy its Firebase UID from Firebase Authentication > Users. Then add that UID to `PREVIEW_ALLOWED_UIDS` in Render. Set the local flag back to `false` after account creation. Do not set the flag to true on the hosted static site.
- The preview uses a non-public test account. Do not invite other users or store sensitive/irreplaceable data. Back up database content independently.
- Never put Firebase service-account JSON, database URLs or other secrets in GitHub, chat, source files or browser variables. Enter them directly in provider dashboards.
- Keep all services on Free plans. Review each dashboard's cost summary before confirming; do not add a payment method or upgrade. Free-plan availability and quotas may change.

### Preview provider setup

1. Create a Neon Free project in Singapore and copy its pooled or direct PostgreSQL connection string with SSL enabled.
2. In Render, create a Blueprint from the `dev` branch with Blueprint path `render-preview.yaml`; review that both services are Free and no paid database or add-on is selected.
3. Enter the Neon `DATABASE_URL`, Firebase project ID, private Firebase service-account JSON and owner UID when prompted. Enter the Firebase web app values for the static frontend.
4. Add the Render frontend hostname to Firebase Authentication's authorised domains.
5. Wait for the API and static-site deploys. Verify `/health` returns `environment: preview`, then sign in with the allowlisted verified account.

## Authentication setup

Create a Firebase project on the no-cost Spark plan. In Firebase Authentication, enable Email/Password sign-in and email verification. Configure the authorised domains for the final frontend URL.

Frontend build-time variables (public Firebase web app configuration):
- VITE_FIREBASE_API_KEY
- VITE_FIREBASE_AUTH_DOMAIN
- VITE_FIREBASE_PROJECT_ID
- VITE_FIREBASE_APP_ID
- VITE_TERMS_VERSION
- VITE_PRIVACY_VERSION
- VITE_PREVIEW_SIGNUP_ENABLED (local owner-account bootstrap only; false on hosted preview)

Backend environment:
- FIREBASE_PROJECT_ID
- FIREBASE_SERVICE_ACCOUNT_JSON (private service-account JSON; never commit or expose it)
- PREVIEW_ALLOWED_UIDS (comma-separated Firebase UID allowlist; required for private preview)
- TERMS_VERSION and PRIVACY_VERSION (must match the published final documents before public launch)
- FREE_DAILY_EMAIL_LIMIT (set to 0 in preview; initial future Free cap: 5 per account per UTC day)
- FREE_SAVED_BOARD_LIMIT (initial Free cap: 10 saved job boards per account)
- FREE_ACTIVE_APPLICATION_LIMIT (initial Free cap: 50 active applications per account)
- FREE_ACCOUNT_RESUME_STORAGE_LIMIT_BYTES (initial Free cap: 25 MiB cumulative PDF attachments per account)
- APP_ACCESS_TOKEN (server-side scheduler secret only; omit in preview)
- DATABASE_URL
- APP_SECRET_KEY and TOKEN_ENCRYPTION_KEY for Gmail OAuth state and token encryption
- GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and GOOGLE_REDIRECT_URI

Do not paste secrets in chat or commit them. Set them in provider dashboards. Production startup refuses to start while legal version variables are still draft or Firebase service credentials are missing. Account registration remains disabled in the hosted preview; production registration requires the published, operator-approved policy versions and working Firebase configuration.

## Published legal documents and registration

- Public Terms of Service and Privacy Policy are version **1.0.0**, effective **1 January 2027**: /legal/terms-of-service.html and /legal/privacy-policy.html.
- The public [Grievance Redressal page](/legal/grievance-redressal.html) identifies the individual operator as Grievance Officer and lists the monitored service contact nustmail.support@gmail.com. The service stores user-submitted account records, so the baseline IT intermediary grievance disclosure is included.
- The policy documents are issued by the operator and describe the current product. They are not represented as lawyer-reviewed or government-approved.
- NustMail is currently free, does not collect payments, sell subscriptions or facilitate buyer/seller transactions. The Consumer Protection (E-Commerce) Rules applicability is assessed on that current non-transactional model and must be reassessed before introducing paid services, subscriptions, seller listings or marketplace transactions.
- The Grievance Officer's name is published to meet the applicable intermediary disclosure. No residential address is published. The support mailbox is monitored.
- Production configuration publishes the v1.0.0 policy versions and enables the normal Firebase registration path. The private preview remains a separate environment: both policy versions remain draft, signup remains off and the backend UID allowlist remains enforced.
- Public production registration requires the production Render services and database, Firebase Admin/web settings and authorised frontend domain. Gmail sending is optional and stays disabled until Google OAuth client credentials and a Fernet token-encryption key are configured; those Gmail-only secrets are not required to create accounts. Do not point public users at the private-preview database or relax the preview allowlist.
- DPDP Act provisions scheduled for the 18-month commencement stage are due from 13 May 2027. Review notices, consent/withdrawal, retention, security and data-principal request handling before that commencement date and monitor for later Gazette changes.

## Data migration and legacy records

Migration 0005_saas_accounts adds tenant ownership and account-consent fields. Existing personal records are tagged legacy (the previous profile remains under the unregistered local owner) and are not assigned to newly registered accounts. They should be exported or intentionally migrated by the owner after verifying identity; never expose old personal data to a new user.

## Free-only behavior

- Public job discovery uses no-key public endpoints only. The integration never sends a commercial Jobicy key or calls a credit-metered API.
- Email drafts are generated from the user's saved profile and company research using a deterministic template by default.
- Optional local email polishing uses Ollama only when `OLLAMA_BASE_URL` points to a loopback address on the same machine as the backend. The model runs locally; no hosted AI provider is called. If Ollama is disabled, unavailable or returns invalid output, the template draft is retained.
- Job-description AI extraction is not enabled yet; requirements are taken only from structured source fields until a separately tested local extractor is added.
- Gmail sends use the user's own connected Gmail account; Google applies its account/project quotas.
- Hosted/cloud AI remains disabled. AI usage limits default to zero.
- Do not configure a paid plan or billing profile.

## Local development

1. Copy .env.example to .env.
2. For optional local email polishing, install Ollama on the same machine that runs the backend, pull a model (for example `ollama pull qwen2.5:3b`), and set `OLLAMA_BASE_URL=http://127.0.0.1:11434`. Leave it blank to use templates. This local-only setting is intentionally restricted to loopback HTTP addresses; it will not connect a Render-hosted backend to Ollama on a user's laptop.
3. Start PostgreSQL with docker compose up -d db, or use DATABASE_URL=sqlite:///./jobs.db.
3. Install and migrate backend:

    python -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]"
    export PYTHONPATH=backend
    alembic upgrade head
    uvicorn app.main:app --app-dir backend --reload

4. Configure Firebase web variables in frontend/.env.local (copy frontend/.env.example).
5. Run the frontend with npm install and npm run dev.

## Job discovery

The Find Jobs page provides a user-triggered **Discover Jobs** action. It searches public sources without API keys, paid plans, wallets or metered API credits:

- YubHub's read-only search API. Search is capped at three role queries per run and cached for one hour. Displayed results retain the original employer/career-page URL and the required "Data by YubHub" attribution.
- Jobicy's public remote-jobs API. It is queried only when remote work is enabled. NustMail never sends a Jobicy API key. Results retain and display their Jobicy listing URLs and attribution; they are not represented as direct employer application URLs. A no-key batch-status request checks whether each imported listing is active, closed or unknown. Closed listings are excluded; unknown listings stay unclear and cannot be automatically shortlisted.

Listings are deduplicated by source URL, stored in the shared catalogue, and evaluated against each candidate's private preferences. Missing or non-INR compensation, missing posting dates, unknown bond terms, unconfirmed remote-country eligibility, unavailable structured required skills, and unconfirmed Jobicy availability do not silently pass. The matching engine—not an LLM—makes the final eligible/rejected decision.

Search terms come from the candidate's preferred roles, with a small software-role fallback when no roles are configured. Country filters are derived from the candidate's profile location where recognized. Public-source coverage varies; an empty result does not prove that no suitable vacancies exist.

Manual Greenhouse, Lever and Ashby imports remain available in the advanced section. Users do not need to know board IDs to use automatic discovery. The Discover Jobs action is user-triggered; this feature does not claim that an automatic daily refresh is running.


## Gmail

Gmail OAuth asks for gmail.send, gmail.readonly, openid and email. Tokens are Fernet-encrypted and attached to an account owner. Sending is explicit and manual. For Google OAuth External + Testing apps, Gmail scope refresh tokens can expire after seven days; production use requires Google's applicable verification. A request timeout can leave a draft in Sending to avoid accidental duplicate messages—check Gmail before recovery.

## Checks

    ruff check backend
    alembic upgrade head
    pytest
    cd frontend && npm install && npm audit --audit-level=high && npm run build
