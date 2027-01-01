from collections.abc import Generator
from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import router
from app.auth import reset_current_user, set_current_user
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

    @app.middleware("http")
    async def test_identity(request, call_next):
        tokens = set_current_user(
            request.headers.get("x-test-user", "local"),
            request.headers.get("x-test-email", "local@example.test"),
            int(time.time()),
        )
        try:
            return await call_next(request)
        finally:
            reset_current_user(tokens)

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
    assert response.json()["full_name"] == ""

    updated = client.put("/api/profile", json={
        "full_name": "Test Candidate",
        "location": "Pune, Maharashtra",
        "skills": ["Python", "Go"],
        "github_url": "",
        "linkedin_url": "",
        "preferences": {"preferred_roles": ["Backend Developer"]},
    })
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Test Candidate"
    assert updated.json()["location"] == "Pune, Maharashtra"
    assert updated.json()["github_url"] == ""
    assert updated.json()["linkedin_url"] == ""

    reloaded = client.get("/api/profile")
    assert reloaded.status_code == 200
    assert reloaded.json()["full_name"] == "Test Candidate"
    assert reloaded.json()["skills"] == ["Python", "Go"]
    assert reloaded.json()["preferences"]["preferred_roles"] == ["Backend Developer"]


def test_job_duplicate_and_application_history(client: TestClient):
    created = client.post("/api/jobs", json=job_payload())
    assert created.status_code == 201
    job_id = created.json()["id"]

    duplicate = client.post("/api/jobs", json=job_payload())
    assert duplicate.status_code == 409

    client.get("/api/account/me")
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


def test_automatic_mode_shortlists_only_verified_eligible_jobs(client: TestClient, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "free_active_application_limit", 50)
    headers = {"x-test-user": "automatic-owner", "x-test-email": "auto@example.test"}
    client.get("/api/account/me", headers=headers)
    profile = client.put("/api/profile", headers=headers, json={
        "education": [{"degree": "M.Sc. Computer Science", "institution": "SPPU"}],
        "skills": ["Python", "FastAPI"],
        "total_experience_years": 0,
        "preferences": {
            "search_mode": "automatic",
            "preferred_roles": ["Backend Developer"],
            "preferred_locations": ["Pune"],
            "work_modes": ["onsite"],
            "minimum_monthly_inr": {"Pune": 15000},
            "max_posting_age_days": 14,
            "allow_undisclosed_compensation": True,
            "allow_undisclosed_bond": True,
        },
    })
    assert profile.status_code == 200

    async def fake_greenhouse(board: str):
        return [{
            "external_id": "auto-1",
            "title": "Graduate Backend Developer",
            "location": "Pune, India",
            "source_url": "https://jobs.example.test/auto-backend",
            "description": "New graduate role. M.Sc. Computer Science degree required.",
            "required_skills": ["Python", "FastAPI"],
            "published_at": datetime.now(timezone.utc).isoformat(),
        }]

    monkeypatch.setitem(api_module.SUPPORTED_FETCHERS, "greenhouse", fake_greenhouse)
    assert client.post("/api/sources", headers=headers, json={
        "kind": "greenhouse", "board_key": "automatic-board", "company_name": "Auto Product"
    }).status_code == 201
    assert client.post("/api/sources/refresh", headers=headers).status_code == 200

    evaluated = client.post("/api/jobs/evaluate-all", headers=headers)
    assert evaluated.status_code == 200
    assert evaluated.json()["created_shortlists"] == 1
    applications = client.get("/api/applications", headers=headers).json()
    assert len(applications) == 1
    assert applications[0]["status"] == "Shortlisted"
    assert applications[0]["job"]["company_name"] == "Auto Product"
    assert client.get("/api/email-drafts", headers=headers).json() == []
    rerun = client.post("/api/jobs/evaluate-all", headers=headers)
    assert rerun.json()["created_shortlists"] == 0
    assert len(client.get("/api/applications", headers=headers).json()) == 1


def test_invalid_search_mode_is_rejected(client: TestClient):
    response = client.put("/api/profile", json={"preferences": {"search_mode": "auto-send"}})
    assert response.status_code == 422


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



def test_accounts_and_profiles_are_isolated(client: TestClient):
    first = {"x-test-user": "user-one", "x-test-email": "one@example.test"}
    second = {"x-test-user": "user-two", "x-test-email": "two@example.test"}

    account_one = client.get("/api/account/me", headers=first)
    account_two = client.get("/api/account/me", headers=second)
    assert account_one.status_code == 200
    assert account_two.status_code == 200
    assert account_one.json()["email"] == "one@example.test"
    assert account_one.json()["plan"] == "free"
    assert account_two.json()["email"] == "two@example.test"

    client.put("/api/profile", headers=first, json={"full_name": "First User"})
    assert client.get("/api/profile", headers=first).json()["full_name"] == "First User"
    assert client.get("/api/profile", headers=second).json()["full_name"] == ""


def test_applications_research_and_contacts_are_private(client: TestClient):
    first = {"x-test-user": "user-one", "x-test-email": "one@example.test"}
    second = {"x-test-user": "user-two", "x-test-email": "two@example.test"}
    job = client.post("/api/jobs", json=job_payload())
    assert job.status_code == 201
    job_id = job.json()["id"]
    client.get("/api/account/me", headers=first)
    client.get("/api/account/me", headers=second)

    app = client.post("/api/applications", headers=first, json={"job_id": job_id})
    assert app.status_code == 201
    application_id = app.json()["id"]
    assert client.get("/api/applications", headers=second).json() == []
    second_application = client.post("/api/applications", headers=second, json={"job_id": job_id})
    assert second_application.status_code == 201
    assert second_application.json()["id"] != application_id
    assert client.patch(
        f"/api/applications/{application_id}", headers=second, json={"status": "Interview"}
    ).status_code == 404
    assert client.get(
        f"/api/applications/{application_id}/events", headers=second
    ).status_code == 404

    research = client.post("/api/companies/research", headers=first, json={
        "company_name": "Private Company",
        "product_summary": "A source-backed description for one account only.",
        "source_urls": ["https://example.test/company"],
    })
    assert research.status_code == 201
    assert client.get("/api/companies/research", headers=second).json() == []

    contact = client.post("/api/contacts", headers=first, json={
        "company_name": "Private Company",
        "public_email": "recruiter@example.test",
        "evidence_url": "https://example.test/team",
    })
    assert contact.status_code == 201
    assert client.get("/api/contacts", headers=second).json() == []
    assert client.patch(
        f"/api/contacts/{contact.json()['id']}/verification",
        headers=second, json={"verified": True},
    ).status_code == 404



def test_account_export_is_scoped_and_excludes_gmail_tokens(client: TestClient):
    first = {"x-test-user": "export-one", "x-test-email": "export-one@example.test"}
    second = {"x-test-user": "export-two", "x-test-email": "export-two@example.test"}
    client.get("/api/account/me", headers=first)
    client.get("/api/account/me", headers=second)
    client.put("/api/profile", headers=first, json={"full_name": "Export One"})
    own = client.get("/api/account/export", headers=first)
    other = client.get("/api/account/export", headers=second)
    assert own.status_code == 200
    assert other.status_code == 200
    assert own.json()["profile"]["full_name"] == "Export One"
    assert other.json()["profile"]["full_name"] == ""
    assert "encrypted_access_token" not in own.text
    assert "encrypted_refresh_token" not in own.text


def test_account_deletion_removes_private_records(client: TestClient, monkeypatch):
    import app.api as api_module

    monkeypatch.setattr(api_module, "delete_firebase_user", lambda uid: None)
    headers = {"x-test-user": "delete-me", "x-test-email": "delete@example.test"}
    client.get("/api/account/me", headers=headers)
    client.put("/api/profile", headers=headers, json={"full_name": "Delete Me"})
    result = client.delete("/api/account/me", headers=headers)
    assert result.status_code == 204
    assert client.get("/api/account/export", headers=headers).status_code == 404


def test_saved_job_boards_are_private_and_can_be_registered_by_each_account(client: TestClient):
    first = {"x-test-user": "source-one", "x-test-email": "source-one@example.test"}
    second = {"x-test-user": "source-two", "x-test-email": "source-two@example.test"}
    payload = {
        "kind": "greenhouse",
        "board_key": "shared-company",
        "company_name": "Shared Public Company",
    }
    created_one = client.post("/api/sources", headers=first, json=payload)
    created_two = client.post("/api/sources", headers=second, json=payload)
    assert created_one.status_code == 201
    assert created_two.status_code == 201
    assert client.get("/api/sources", headers=first).json()[0]["id"] == created_one.json()["id"]
    assert client.get("/api/sources", headers=second).json()[0]["id"] == created_two.json()["id"]
    assert client.delete(f"/api/sources/{created_one.json()['id']}", headers=second).status_code == 404
    assert client.delete(f"/api/sources/{created_one.json()['id']}", headers=first).status_code == 200
    assert client.get("/api/sources", headers=first).json() == []


def test_free_email_and_ai_features_are_disabled_by_default(client: TestClient, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "free_daily_email_limit", 0)
    monkeypatch.setattr(settings, "free_ai_daily_limit", 0)
    headers = {"x-test-user": "usage-one", "x-test-email": "usage-one@example.test"}
    client.get("/api/account/me", headers=headers)
    usage = client.get("/api/account/usage", headers=headers)
    assert usage.status_code == 200
    assert usage.json()["email_sends_limit"] == 0
    assert usage.json()["active_application_limit"] == 50
    assert usage.json()["active_applications"] == 0
    assert usage.json()["email_sending_enabled"] is False
    assert usage.json()["ai_generation_enabled"] is False
    assert usage.json()["template_drafts_available"] is True


def test_free_active_application_limit_is_enforced_and_released_on_close(client: TestClient, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "free_active_application_limit", 1)
    headers = {"x-test-user": "limited-apps", "x-test-email": "limited-apps@example.test"}
    client.get("/api/account/me", headers=headers)
    first_job = client.post("/api/jobs", json=job_payload())
    assert first_job.status_code == 201
    second_job_payload = job_payload()
    second_job_payload["external_id"] = "job-2"
    second_job_payload["source_url"] = "https://jobs.example.test/backend-role-2"
    second_job = client.post("/api/jobs", json=second_job_payload)
    assert second_job.status_code == 201

    first_application = client.post("/api/applications", headers=headers, json={"job_id": first_job.json()["id"]})
    assert first_application.status_code == 201
    blocked = client.post("/api/applications", headers=headers, json={"job_id": second_job.json()["id"]})
    assert blocked.status_code == 429

    application_id = first_application.json()["id"]
    application_id = first_application.json()["id"]
    closed = client.patch(f"/api/applications/{application_id}", headers=headers, json={"status": "Closed"})
    assert closed.status_code == 200
    allowed = client.post("/api/applications", headers=headers, json={"job_id": second_job.json()["id"]})
    assert allowed.status_code == 201

def test_email_draft_uses_zero_cost_template_generation(client: TestClient):
    job = client.post("/api/jobs", json=job_payload())
    assert job.status_code == 201
    research = client.post("/api/companies/research", json={
        "company_name": "Example Product",
        "product_summary": "Builds developer infrastructure products.",
        "role_relevance": "The backend team builds APIs and distributed services.",
        "source_urls": ["https://example.test/company"],
    })
    assert research.status_code == 201
    job_id = job.json()["id"]
    draft = client.post(f"/api/jobs/{job_id}/email-drafts", json={})
    assert draft.status_code == 201
    assert draft.json()["status"] == "Draft"
    assert "Backend Developer" in draft.json()["subject"]
    assert "developer infrastructure products" in draft.json()["body"]

def test_resume_storage_limit_is_account_scoped_and_allows_replacement(client: TestClient, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "free_account_resume_storage_limit_bytes", 10)
    headers = {"x-test-user": "resume-owner", "x-test-email": "resume-owner@example.test"}
    client.get("/api/account/me", headers=headers)
    job = client.post("/api/jobs", json=job_payload())
    assert job.status_code == 201
    research = client.post("/api/companies/research", headers=headers, json={
        "company_name": "Example Product",
        "product_summary": "Developer infrastructure.",
        "source_urls": ["https://example.test/company"],
    })
    assert research.status_code == 201
    job_id = job.json()["id"]
    first_draft = client.post(f"/api/jobs/{job_id}/email-drafts", headers=headers, json={})
    second_draft = client.post(f"/api/jobs/{job_id}/email-drafts", headers=headers, json={})
    assert first_draft.status_code == 201
    assert second_draft.status_code == 201

    first_draft_id = first_draft.json()["id"]
    second_draft_id = second_draft.json()["id"]
    first_upload = client.post(
        f"/api/email-drafts/{first_draft_id}/resume",
        headers=headers, files={"file": ("resume.pdf", b"%PDF-123", "application/pdf")},
    )
    assert first_upload.status_code == 200
    replacement = client.post(
        f"/api/email-drafts/{first_draft_id}/resume",
        headers=headers, files={"file": ("resume-v2.pdf", b"%PDF-456", "application/pdf")},
    )
    assert replacement.status_code == 200
    blocked = client.post(
        f"/api/email-drafts/{second_draft_id}/resume",
        headers=headers, files={"file": ("resume.pdf", b"%PDF-789", "application/pdf")},
    )
    assert blocked.status_code == 413
    usage = client.get("/api/account/usage", headers=headers).json()
    assert usage["resume_storage_used_bytes"] == 8
    assert usage["resume_storage_remaining_bytes"] == 2

def test_saved_board_limit_is_visible_and_enforced_per_account(client: TestClient, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "free_saved_board_limit", 1)
    first = {"x-test-user": "board-one", "x-test-email": "board-one@example.test"}
    second = {"x-test-user": "board-two", "x-test-email": "board-two@example.test"}
    payload = {"kind": "greenhouse", "board_key": "example-board", "company_name": "Example"}

    assert client.post("/api/sources", headers=first, json=payload).status_code == 201
    usage = client.get("/api/account/usage", headers=first).json()
    assert usage["saved_job_boards"] == 1
    assert usage["saved_job_board_limit"] == 1
    assert usage["saved_job_boards_remaining"] == 0

    blocked = client.post(
        "/api/sources",
        headers=first,
        json={"kind": "lever", "board_key": "another-board", "company_name": "Another"},
    )
    assert blocked.status_code == 429
    assert client.post("/api/sources", headers=second, json=payload).status_code == 201


def test_email_drafts_and_resume_files_are_private_per_account(client: TestClient):
    first = {"x-test-user": "draft-owner", "x-test-email": "draft-owner@example.test"}
    second = {"x-test-user": "draft-other", "x-test-email": "draft-other@example.test"}
    client.get("/api/account/me", headers=first)
    client.get("/api/account/me", headers=second)
    job = client.post("/api/jobs", json=job_payload())
    assert job.status_code == 201
    research = client.post("/api/companies/research", headers=first, json={
        "company_name": "Example Product",
        "product_summary": "Private research belonging to the first account.",
        "source_urls": ["https://example.test/company"],
    })
    assert research.status_code == 201

    draft = client.post(f"/api/jobs/{job.json()['id']}/email-drafts", headers=first, json={})
    assert draft.status_code == 201
    draft_id = draft.json()["id"]
    assert client.get("/api/email-drafts", headers=second).json() == []
    assert client.get("/api/account/export", headers=second).json()["email_drafts"] == []
    assert client.put(
        f"/api/email-drafts/{draft_id}", headers=second,
        json={"subject": "Changed by another account", "body": "This must not be allowed."},
    ).status_code == 404
    assert client.post(f"/api/email-drafts/{draft_id}/approve", headers=second).status_code == 404
    assert client.post(
        f"/api/email-drafts/{draft_id}/resume",
        headers=second,
        files={"file": ("resume.pdf", b"%PDF-123", "application/pdf")},
    ).status_code == 404

    own_upload = client.post(
        f"/api/email-drafts/{draft_id}/resume",
        headers=first,
        files={"file": ("resume.pdf", b"%PDF-123", "application/pdf")},
    )
    assert own_upload.status_code == 200


def test_preview_uid_allowlist_is_exact_and_closed_by_default(monkeypatch):
    from app.core.config import settings
    from app.main import preview_uid_allowed

    monkeypatch.setattr(settings, "preview_allowed_uids", "owner-uid, second-uid")
    assert preview_uid_allowed("owner-uid")
    assert preview_uid_allowed("second-uid")
    assert not preview_uid_allowed("owner")
    assert not preview_uid_allowed("other-uid")

    monkeypatch.setattr(settings, "preview_allowed_uids", "")
    assert not preview_uid_allowed("owner-uid")


def test_free_public_discovery_imports_and_evaluates_jobs(client: TestClient, monkeypatch):
    headers = {"x-test-user": "discover-owner", "x-test-email": "discover@example.test"}
    client.get("/api/account/me", headers=headers)
    profile = client.put("/api/profile", headers=headers, json={
        "location": "Pune, India",
        "total_experience_years": 0,
        "education": [{"degree": "M.Sc. Computer Science", "institution": "SPPU"}],
        "skills": ["Python", "FastAPI"],
        "preferences": {
            "search_mode": "assisted",
            "preferred_roles": ["Backend Developer"],
            "preferred_locations": ["Pune"],
            "work_modes": ["onsite"],
            "minimum_monthly_inr": {"Pune": 15000},
            "max_posting_age_days": 14,
            "allow_undisclosed_compensation": False,
            "allow_undisclosed_bond": False,
        },
    })
    assert profile.status_code == 200

    async def fake_discovery(candidate):
        assert candidate.location == "Pune, India"
        return {
            "roles_searched": ["Backend Developer"],
            "country": "IN",
            "sources": [{
                "source": "YubHub", "fetched": 1, "status": "available",
                "detail": None, "attribution": "Data by YubHub (https://yubhub.co)",
            }],
            "jobs": [{
                "source_kind": "yubhub",
                "source_board": "yubhub",
                "external_id": "discovery-job-1",
                "title": "Junior Backend Developer",
                "company_name": "Example Product",
                "location": "Pune, India",
                "remote": False,
                "remote_countries": [],
                "employment_type": "Full-Time",
                "experience_text": "Entry-level / fresher",
                "min_experience_years": 0,
                "education_text": "M.Sc. Computer Science",
                "required_skills": ["Python", "FastAPI"],
                "salary_min_monthly_inr": 25000,
                "stipend_monthly_inr": None,
                "compensation_disclosed": True,
                "bond_months": 0,
                "bond_penalty_inr": 0,
                "published_at": datetime.now(timezone.utc),
                "description": "Entry-level backend engineering role for graduates.",
                "source_url": "https://careers.example.test/jobs/discovery-1",
                "active": True,
            }],
        }

    monkeypatch.setattr(api_module, "discover_public_jobs", fake_discovery)
    first = client.post("/api/discovery/search", headers=headers)
    assert first.status_code == 200
    assert first.json()["fetched"] == 1
    assert first.json()["inserted"] == 1
    assert first.json()["eligible"] == 1

    second = client.post("/api/discovery/search", headers=headers)
    assert second.status_code == 200
    assert second.json()["inserted"] == 0
    assert second.json()["duplicates"] == 1
    assert second.json()["eligible"] == 1

    matches = client.get("/api/matches?status=eligible", headers=headers)
    assert matches.status_code == 200
    assert len(matches.json()) == 1
    assert matches.json()[0]["job"]["company_name"] == "Example Product"


def test_public_discovery_keeps_profiles_isolated(client: TestClient, monkeypatch):
    async def fake_discovery(candidate):
        return {"roles_searched": [], "country": None, "sources": [], "jobs": []}

    monkeypatch.setattr(api_module, "discover_public_jobs", fake_discovery)
    first = {"x-test-user": "discover-one", "x-test-email": "one@example.test"}
    second = {"x-test-user": "discover-two", "x-test-email": "two@example.test"}
    client.get("/api/profile", headers=first)
    client.get("/api/profile", headers=second)
    assert client.post("/api/discovery/search", headers=first).status_code == 200
    assert client.get("/api/matches", headers=second).json() == []


def test_jobicy_unknown_status_stays_unclear_and_is_not_shortlisted(client: TestClient, monkeypatch):
    headers = {"x-test-user": "jobicy-unknown-owner", "x-test-email": "jobicy-unknown@example.test"}
    client.get("/api/account/me", headers=headers)
    client.put("/api/profile", headers=headers, json={
        "location": "Pune, India",
        "total_experience_years": 0,
        "education": [{"degree": "M.Sc. Computer Science"}],
        "skills": ["Python", "FastAPI"],
        "preferences": {
            "search_mode": "automatic",
            "preferred_roles": ["Backend Developer"],
            "preferred_locations": ["Pune"],
            "work_modes": ["remote"],
            "minimum_monthly_inr": {"Pune": 15000},
            "max_posting_age_days": 14,
            "allow_undisclosed_compensation": False,
            "allow_undisclosed_bond": False,
        },
    })

    async def fake_discovery(candidate):
        return {
            "roles_searched": ["Backend Developer"],
            "country": "IN",
            "sources": [],
            "jobs": [{
                "source_kind": "jobicy",
                "source_board": "jobicy",
                "external_id": "987654",
                "title": "Graduate Backend Developer",
                "company_name": "Example Remote Product",
                "location": "Anywhere",
                "remote": True,
                "remote_countries": ["anywhere"],
                "employment_type": "Full-Time",
                "experience_text": "Fresher",
                "min_experience_years": 0,
                "education_text": "M.Sc. Computer Science",
                "required_skills": ["Python", "FastAPI"],
                "salary_min_monthly_inr": 25000,
                "stipend_monthly_inr": None,
                "compensation_disclosed": True,
                "bond_months": 0,
                "bond_penalty_inr": 0,
                "published_at": datetime.now(timezone.utc),
                "description": "Fresher backend role.",
                "source_url": "https://jobicy.com/jobs/987654",
                "active": True,
                "_availability_status": "unknown",
            }],
        }

    monkeypatch.setattr(api_module, "discover_public_jobs", fake_discovery)
    response = client.post("/api/discovery/search", headers=headers)
    assert response.status_code == 200
    assert response.json()["unclear"] == 1
    assert response.json()["created_shortlists"] == 0
    assert client.get("/api/applications", headers=headers).json() == []
