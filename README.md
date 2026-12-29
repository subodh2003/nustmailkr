# Job Search & Outreach Platform

Personal-first job discovery, eligibility screening and application tracking. The repository is being built in phases; integrations that need external accounts remain opt-in.

## Implemented in the current development branch

- FastAPI backend with SQLAlchemy persistence and PostgreSQL/SQLite configuration.
- Seeded, editable candidate profile with education, skills, projects, links and job preferences.
- Public job-board ingestion adapters for Greenhouse, Lever and Ashby.
- Listing URL/source-ID deduplication, source fetch timestamps and per-listing verification timestamps.
- Rule-based compatibility score (0–100), skill gaps and explicit \`eligible\`, \`unclear\` and \`rejected\` outcomes.
- Conservative checks for experience, education, location, remote eligibility from India, published compensation, bonds and excluded employers.
- Application tracker with duplicate-application protection and manual status updates.
- React, TypeScript, Vite and Tailwind dashboard for discovery, shortlist review, candidate settings and application tracking.
- Docker Compose services for PostgreSQL, Redis, API and frontend; GitHub Actions checks for backend and frontend.

## Not implemented yet

Scheduled discovery/Celery tasks, full job re-verification and closure detection, richer company research, verified recruiter/contact discovery, AI email generation, Gmail OAuth/drafts/reply sync, approval-based email sending and application event history are follow-on phases. The UI does not claim those integrations are connected.

## Quick start with Docker

1. Copy \`.env.example\` to \`.env\`.
2. Run \`docker compose up --build\`.
3. Open the dashboard at http://localhost:5173.
4. Open the API docs at http://localhost:8000/docs.

The database is persisted in the \`postgres_data\` Docker volume.

## Local development

Backend:

\`\`\`bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
export PYTHONPATH=backend
export DATABASE_URL=sqlite:///./jobs.db
uvicorn app.main:app --app-dir backend --reload
\`\`\`

Frontend (in another terminal):

\`\`\`bash
cd frontend
npm install
npm run dev
\`\`\`

Set \`VITE_API_BASE_URL\` when the API is not at \`http://localhost:8000/api\`.

## Job-board ingestion

Use a public board slug from the platform's company careers URL:

- \`POST /api/sources/greenhouse/{board_slug}/ingest\`
- \`POST /api/sources/lever/{site_slug}/ingest\`
- \`POST /api/sources/ashby/{board_name}/ingest\`

The API imports records returned by the public job-board endpoints. It does not scrape sites that disallow access. Imported listings may not include salary, degree or experience fields; those gaps are visible to the matching engine and can lead to an \`unclear\` result. A successful source fetch confirms that the endpoint returned a listing, not that the employer independently reconfirmed the vacancy.

You can also add a listing manually with \`POST /api/jobs\`. Then call \`POST /api/jobs/evaluate-all\` or \`POST /api/jobs/{id}/evaluate\`.

## Tests and checks

\`\`\`bash
ruff check backend
pytest
cd frontend && npm run build
\`\`\`

## Important security notes

This first personal-use version does not include user authentication or authorization. Run it only on a trusted local network; do not expose the API or dashboard publicly. Keep API credentials in \`.env\`, never in frontend variables or source control. Gmail sending will require an explicit approval flow and will not be automated without confirmation. Use a strong PostgreSQL password before deploying beyond local development.
