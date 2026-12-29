# Job Search & Outreach Platform

Personal-first job discovery, eligibility screening, company research and application outreach. This is a modular foundation; integrations that need external accounts remain opt-in and are never represented as connected until configured.

## Implemented

- FastAPI backend with SQLAlchemy persistence, PostgreSQL/SQLite configuration and Alembic migrations.
- Editable candidate profile including education, skills, projects, links and matching preferences.
- Public job-board adapters for Greenhouse, Lever and Ashby; duplicate protection, source refresh times and active/inactive tracking.
- Rule-based match score (0–100), skill gaps, reasons and separate eligible / unclear / rejected states. Missing experience, degree or remote-from-India information is not silently treated as eligible.
- Conservative checks for role type, experience, education, location, remote eligibility, compensation, bonds and excluded employers.
- Evidence-linked company research records. Facts are manually entered with source URLs; the app does not claim to autonomously verify internal company information.
- Recruiter/contact records with evidence URLs and a manual verification step. No guessed email patterns; unverified contacts cannot be used as approved email recipients.
- OpenAI-powered personalised email draft generation from the candidate profile, job listing and stored company research. Drafts are editable.
- Explicit draft approval state. Approval does not send email; resume attachment remains a send-time requirement.
- Application tracking, status history and follow-up records.
- React, TypeScript, Vite and Tailwind dashboard for overview, job discovery, shortlist review, company research, contacts, email drafts, applications and editable candidate settings.
- Docker Compose services for PostgreSQL, Redis, API and frontend; GitHub Actions checks for backend and frontend.

## Not implemented / integration limits

- Company research and recruiter discovery are not autonomous web crawlers. Add only publicly documented facts and professional contacts with evidence links.
- Gmail OAuth, draft sync, message sending, reply sync and email history from Gmail are not connected yet. No email is sent by this application.
- Celery/Redis services are included in the runtime, but scheduled discovery and follow-up jobs are not wired yet.
- Multi-user authentication and authorization are not implemented. Run only on a trusted local machine/network; do not expose this service publicly.
- Some job boards do not expose salary, degree or experience fields through their public endpoints. These are not fabricated; use the original job description and mark unclear listings for review.

## Quick start with Docker

1. Copy \`.env.example\` to \`.env\`.
2. Add your OpenAI API key to \`.env\` only when you want to generate drafts.
3. Run \`docker compose up --build\`.
4. Open the dashboard at http://localhost:5173 and API docs at http://localhost:8000/docs.

The database is persisted in the \`postgres_data\` Docker volume.

## Local development

Backend:

\`\`\`bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
export PYTHONPATH=backend
alembic upgrade head
uvicorn app.main:app --app-dir backend --reload
\`\`\`

Frontend (in another terminal):

\`\`\`bash
cd frontend
npm install
npm run dev
\`\`\`

Set \`VITE_API_BASE_URL\` when the API is not at \`http://localhost:8000/api\`.

## Job-board discovery

Enter a company board slug from its careers page in Discover Jobs:

- Greenhouse: \`POST /api/sources/greenhouse/{board_slug}/ingest\`
- Lever: \`POST /api/sources/lever/{site_slug}/ingest\`
- Ashby: \`POST /api/sources/ashby/{board_name}/ingest\`

You can set the display company name as an optional \`company_name\` query parameter. The app uses public board endpoints, does not scrape sites that disallow access, and never fabricates records. A source refresh updates verification timestamps and marks previously imported jobs absent from the returned board as inactive. This is a source-feed check, not a manual confirmation from the employer.

## Company research and contacts

Add product descriptions, documented technology stack, recent initiatives and one or more public source URLs in Company Research. Only saved research is supplied to the email generator. Add professional recruiter contacts with an evidence URL. New contact records start unverified; review the evidence before marking an email verified. No email guessing is performed.

## Email drafts

Configure \`OPENAI_API_KEY\` and optionally \`OPENAI_MODEL\` in the backend environment. Generate a draft only after storing company research. The draft includes candidate project relevance, GitHub/LinkedIn, immediate availability and relocation/compensation instructions from the profile and listing. Review and edit every email. Approval only changes the internal draft status; Gmail sending and resume attachment are not implemented.

## Tests and checks

\`\`\`bash
ruff check backend
pytest
cd frontend && npm run build
\`\`\`

## Security notes

Secrets belong in \`.env\`, never frontend variables or source control. The current build is single-user without authentication; do not expose it publicly. Gmail credentials are not stored because Gmail OAuth has not been implemented. Use a strong PostgreSQL password before deploying beyond local development.


## Gmail OAuth setup

1. In Google Cloud Console, create a Web application OAuth client and enable the Gmail API.
2. Add `http://localhost:8000/api/integrations/gmail/callback` as an authorised redirect URI.
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, `APP_SECRET_KEY` and `TOKEN_ENCRYPTION_KEY` in `.env`.
4. Generate `APP_SECRET_KEY` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
5. Generate the Fernet key with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
6. Open Settings → Gmail integration → Connect Gmail and complete Google's consent screen.

Tokens are encrypted at rest. The integration requests Gmail send and read-only scopes. Review and edit every generated email, verify the recipient's public evidence, upload a PDF resume (maximum 10 MB), and approve before pressing the separate **Send approved email** action. Approval alone never sends. Use **Sync Gmail replies** in Settings to record incoming thread replies.