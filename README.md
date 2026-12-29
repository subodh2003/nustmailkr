# Job Search & Outreach Platform

A single-user workspace for discovering fresher software-development roles, checking fit against a candidate profile, researching product companies, preparing evidence-based outreach and tracking applications.

## Current features

- FastAPI, SQLAlchemy, PostgreSQL/SQLite and Alembic.
- Candidate profile and editable job preferences.
- Public Greenhouse, Lever and Ashby board ingestion with deduplication and re-verification.
- Deterministic role, experience, education, location, India-remote, salary and bond screening; unknown eligibility stays unclear.
- Evidence-linked company research and recruiter contacts. Contacts must be manually verified before their email can be approved.
- OpenAI-generated, editable outreach drafts using saved candidate/project and company context.
- Gmail OAuth, encrypted token storage, PDF resume attachment (5 MB maximum), explicit approval before send, and sent-thread reply sync.
- Application status history and follow-up records.
- React/TypeScript dashboard with a private workspace access-key screen.

## Free deployment

GitHub stores the source and runs CI. GitHub Pages only serves static files; it cannot run the FastAPI API or database. The included `render.yaml` configures a free Render static frontend and free Render API, with Neon Free PostgreSQL for persistent data.

Free tiers have limits: Render grants 750 free instance-hours per workspace each calendar month; its free API sleeps after 15 minutes without inbound traffic and can take about a minute to wake. Render's free Postgres expires after 30 days, so do **not** use it for this app's database. Neon Free currently includes 1 GB Postgres storage, 100 CU-hours and 5 GB public network transfer per project/month; Neon computes scale to zero after five idle minutes. Provider limits can change; check current dashboards before deployment.

### Deploy steps

1. Push this repository to GitHub and connect it to Render using **New → Blueprint**. Select this repository and deploy the services in `render.yaml`.
2. Create a Neon Free project. Set its **direct (unpooled) PostgreSQL connection string** as `DATABASE_URL` on the Render API service; use the connection string with SSL enabled (`sslmode=require`). The API uses SQLAlchemy's own connection pool, and Alembic migrations run at service startup. The app normalizes `postgres://` and `postgresql://` URLs to the psycopg 3 SQLAlchemy driver.
3. Set `APP_ACCESS_TOKEN` to a long random secret. Generate one locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. This is the key entered on the frontend unlock screen; never commit it.
4. Set `TOKEN_ENCRYPTION_KEY` to a Fernet key generated with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
5. Add `OPENAI_API_KEY` for AI email draft generation.
6. For Gmail, create a Google OAuth Web application, enable the Gmail API, and add this authorised redirect URI: `https://nustmailkr-api.onrender.com/api/integrations/gmail/callback`. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` on the API service. Keep `GOOGLE_REDIRECT_URI`, `FRONTEND_URL` and `CORS_ORIGINS` aligned with the actual Render service URLs if Render assigns different hostnames.
7. Open the frontend URL, enter `APP_ACCESS_TOKEN`, save source-backed company research, verify recruiter contact details, review the generated email, attach a PDF resume, approve, then explicitly send.
8. In GitHub **Settings → Secrets and variables → Actions**, add repository variable `API_BASE_URL` with the API root, for example `https://nustmailkr-api.onrender.com/api`, and repository secret `WORKSPACE_ACCESS_TOKEN` with the exact same value as `APP_ACCESS_TOKEN`. Do not put the access token in a variable or commit it. After this pull request is merged into the repository's default branch, `.github/workflows/daily-discovery.yml` runs every day at 09:00 India time; you can also start it from **Actions → Daily job-board refresh → Run workflow**.

The access key is held in browser `sessionStorage` for the active tab only. Rotate it by changing `APP_ACCESS_TOKEN` on Render and re-entering the key in the browser. Never expose the API without the access key.

### Free-tier behaviour

- The frontend is a static site on a provider CDN.
- The API runs on Render Free and sleeps after 15 minutes idle; the first request after sleep can take around one minute.
- Neon Free is used instead of Render Postgres because Render's free Postgres expires after 30 days.
- Resume PDFs and Gmail tokens are stored in Postgres; Gmail tokens are Fernet-encrypted.
- GitHub Actions refreshes registered job boards once daily at 09:00 India time and re-evaluates active jobs using the saved board registry. This avoids a paid worker, Redis instance or persistent disk. Scheduled workflows run from the repository's default branch after this PR is merged.

## Local development

1. Copy `.env.example` to `.env`.
2. Start PostgreSQL with `docker compose up -d db`, or set `DATABASE_URL=sqlite:///./jobs.db`.
3. Install backend dependencies and run migrations:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
export PYTHONPATH=backend
alembic upgrade head
uvicorn app.main:app --app-dir backend --reload
```

4. In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_BASE_URL` if the API is not at `http://localhost:8000/api`. Local development does not require the production access-key middleware.

## Job-board discovery

Enter a board slug from an employer's careers page, then select **Save board** to register it for the daily GitHub Actions refresh. **Import now** fetches immediately and also registers that board. Boards can be paused from the dashboard:

- `POST /api/sources/greenhouse/{board_slug}/ingest`
- `POST /api/sources/lever/{site_slug}/ingest`
- `POST /api/sources/ashby/{board_name}/ingest`
- `GET /api/sources` and `POST /api/sources` manage saved boards.
- `POST /api/sources/refresh` refreshes every enabled board and reports individual failures without stopping the other imports.

The app uses public board endpoints, does not fabricate job records and marks previously imported listings inactive when a board refresh no longer returns them. Public board data often omits salary, degree or experience requirements; those listings remain unclear until a human reviews the original description.

## Gmail safety

For a Google OAuth consent screen configured as External + Testing, refresh tokens for Gmail scopes expire after seven days. Add the Google account you use to the test-user list; expect to reconnect weekly while testing. For persistent use beyond testing, publish the OAuth app and complete whatever verification Google requires for the requested Gmail scopes. See [Google's refresh-token rules](https://developers.google.com/identity/protocols/oauth2#expiration) and [Gmail scope requirements](https://developers.google.com/workspace/gmail/api/auth/scopes).

Gmail requests `gmail.send`, `gmail.readonly`, `openid` and `email`. OAuth state is signed, short-lived and single-use. Access and refresh tokens are encrypted at rest. Sending requires an explicitly approved draft, a contact whose public email has been manually verified, and a PDF resume uploaded to the draft. A network timeout leaves the draft in `Sending` so it cannot be resent accidentally; check Gmail before taking recovery action.

## Tests

```bash
ruff check backend
alembic upgrade head
pytest
cd frontend && npm install && npm run build
```
