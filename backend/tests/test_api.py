from collections.abc import Generator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import router
from app.gmail_api import router as gmail_router
import app.api as api_module
from app.db import Base, get_db
import app.models  # noqa: F401


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app = FastAPI()
    app.include_router(router)
    app.include_router(gmail_router, prefix="/api")
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    engine.dispose()


def job_payload():
    return {
        "source_kind": "manual",
        "source_url": "https://jobs.example.test/backend-role",
        "external_id": "job-1",
        "title": "Backend Developer",
        "company_name": "Example Product",
        "location": "Pune, India",
        "experience_text": "Fresher / entry-level",
        "education_text": "M.Sc. Computer Science or related field",
        "required_skills": ["Python", "FastAPI"],
        "salary_min_monthly_inr": 25000,
        "description": "Backend product engineering role for graduates.",
    }


def test_profile_is_seeded_and_editable(client: TestClient):
    response = client.get("/api/profile")
    assert response.status_code == 200
    assert response.json()["full_name"] == "Subodh Wagh"

    updated = client.put("/api/profile", json={"location": "Pune, Maharashtra"})
    assert updated.status_code == 200
    assert updated.json()["location"] == "Pune, Maharashtra"


def test_job_duplicate_and_application_history(client: TestClient):
    created = client.post("/api/jobs", json=job_payload())
    assert created.status_code == 201
    job_id = created.json()["id"]

    duplicate = client.post("/api/jobs", json=job_payload())
    assert duplicate.status_code == 409

    application = client.post("/api/applications", json={"job_id": job_id})
    assert application.status_code == 201
    application_id = application.json()["id"]

    duplicate_application = client.post("/api/applications", json={"job_id": job_id})
    assert duplicate_application.status_code == 409

    update = client.patch(
        f"/api/applications/{application_id}",
        json={"status": "Interview"},
    )
    assert update.status_code == 200
    assert update.json()["status"] == "Interview"

    events = client.get(f"/api/applications/{application_id}/events")
    assert events.status_code == 200
    assert [event["new_status"] for event in events.json()] == ["Discovered", "Interview"]


def test_contact_is_unverified_until_explicitly_confirmed(client: TestClient):
    response = client.post("/api/contacts", json={
        "company_name": "Example Product",
        "name": "Recruiter",
        "public_email": "recruiter@example.test",
        "evidence_url": "https://example.test/team",
    })
    assert response.status_code == 201
    contact_id = response.json()["id"]
    assert response.json()["verified"] is False

    verified = client.patch(
        f"/api/contacts/{contact_id}/verification",
        json={"verified": True},
    )
    assert verified.status_code == 200
    assert verified.json()["verified"] is True


def test_company_research_requires_source_url(client: TestClient):
    response = client.post("/api/companies/research", json={
        "company_name": "Example Product",
        "product_summary": "Builds workflow software for engineering teams.",
        "technology_stack": ["Python", "PostgreSQL"],
        "role_relevance": "The role includes backend API development.",
        "source_urls": ["https://example.test/about"],
    })
    assert response.status_code == 201
    assert response.json()["source_urls"] == ["https://example.test/about"]


def test_gmail_status_is_explicit_when_not_configured(client: TestClient):
    response = client.get("/api/integrations/gmail/status")
    assert response.status_code == 200
    assert response.json() == {"configured": False, "connected_accounts": []}


def test_registered_source_refreshes_and_deduplicates(client: TestClient, monkeypatch):
    async def fake_greenhouse(board: str):
        assert board == "example-board"
        return [{
            "external_id": "gh-1",
            "title": "Graduate Backend Engineer",
            "company_name": board,
            "location": "Pune, India",
            "source_url": "https://jobs.example.test/graduate-backend",
            "description": "Fresher Python backend role.",
            "published_at": "2026-12-01T10:00:00Z",
        }]

    monkeypatch.setitem(api_module.SUPPORTED_FETCHERS, "greenhouse", fake_greenhouse)
    created = client.post("/api/sources", json={
        "kind": "greenhouse",
        "board_key": "example-board",
        "company_name": "Example Product",
    })
    assert created.status_code == 201
    assert created.json()["enabled"] is True

    first = client.post("/api/sources/refresh")
    assert first.status_code == 200
    assert first.json()["refreshed"] == 1
    assert first.json()["results"][0]["inserted"] == 1

    second = client.post("/api/sources/refresh")
    assert second.status_code == 200
    assert second.json()["results"][0]["inserted"] == 0
    assert second.json()["results"][0]["duplicates"] == 1
    assert len(client.get("/api/jobs").json()) == 1


def test_disabled_source_is_not_refreshed(client: TestClient):
    created = client.post("/api/sources", json={
        "kind": "lever",
        "board_key": "disabled-board",
        "company_name": "Disabled Company",
        "enabled": False,
    })
    assert created.status_code == 201
    response = client.post("/api/sources/refresh")
    assert response.status_code == 200
    assert response.json() == {"refreshed": 0, "failed": 0, "results": []}
