# Job Search & Outreach Platform

A personal-first job discovery, eligibility, company research, recruiter outreach and application tracking platform.

## Status

Initial repository bootstrap. The implementation is being developed in phases; integrations requiring external credentials are opt-in and never represented as connected until authorized.

## Planned stack

- Frontend: React, Vite, TypeScript, Tailwind CSS
- Backend: Python, FastAPI, Pydantic, SQLAlchemy, Alembic
- Database: PostgreSQL
- Jobs/background processing: Redis and Celery (optional worker profile)
- Runtime: Docker Compose

## Candidate defaults

The editable candidate profile and matching preferences are seeded from the project specification. Review and update them in Settings before relying on automated matching.

## Development

The setup instructions will be expanded as application services are added. Never commit `.env` files or OAuth client secrets.
