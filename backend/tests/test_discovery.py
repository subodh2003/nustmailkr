from types import SimpleNamespace

from app.services.discovery import (
    _candidate_country, _items, _jobicy_remote_countries, _jobicy_status_map, _normalized_job,
)


def test_jobicy_public_listing_is_normalized_without_direct_apply_access():
    item = {
        "id": 12345,
        "url": "https://jobicy.com/jobs/12345-backend-developer",
        "jobTitle": "Junior Backend Developer",
        "companyName": "Example Product",
        "jobGeo": "Anywhere",
        "jobLevel": "Junior",
        "jobType": ["Full-Time"],
        "jobDescription": "<p>Entry-level backend role using Python and FastAPI.</p>",
        "pubDate": "2026-12-28T10:00:00+00:00",
        "salaryMin": 120000,
        "salaryCurrency": "INR",
        "salaryPeriod": "yearly",
    }

    result = _normalized_job(item, "jobicy", "India")

    assert result is not None
    assert result["source_url"] == item["url"]
    assert result["remote"] is True
    assert result["remote_countries"] == ["anywhere"]
    assert result["salary_min_monthly_inr"] == 10000
    assert result["compensation_disclosed"] is True
    assert result["experience_text"] == "Junior"
    assert "Entry-level backend role" in result["description"]


def test_yubhub_listing_preserves_employer_url_and_structured_skills():
    item = {
        "id": "job_yb-1",
        "title": "Graduate Python Engineer",
        "company": "Example Company",
        "location": "Remote, India",
        "work_arrangement": "remote",
        "source_url": "https://careers.example.test/jobs/yb-1",
        "experience_level": "entry",
        "salary_range": "INR 3,00,000 per year",
    }

    result = _normalized_job(item, "yubhub", "India")

    assert result is not None
    assert result["source_url"] == item["source_url"]
    assert result["remote"] is True
    assert result["remote_countries"] == ["India"]
    assert result["experience_text"] == "entry-level"
    assert result["compensation_disclosed"] is True
    assert result["salary_min_monthly_inr"] is None


def test_foreign_currency_is_not_converted_or_compared_as_inr():
    item = {
        "id": 12346,
        "url": "https://jobicy.com/jobs/12346-engineer",
        "jobTitle": "Backend Engineer",
        "companyName": "Remote Company",
        "jobGeo": "Anywhere",
        "jobDescription": "Backend engineering role.",
        "salaryMin": 80000,
        "salaryCurrency": "USD",
        "salaryPeriod": "yearly",
    }

    result = _normalized_job(item, "jobicy", "India")

    assert result is not None
    assert result["salary_min_monthly_inr"] is None
    assert result["compensation_disclosed"] is True


def test_invalid_or_incomplete_public_listing_is_skipped():
    assert _normalized_job({"title": "No company"}, "yubhub", "India") is None


def test_yubhub_search_response_envelope_is_parsed():
    payload = {
        "data": {
            "q": "backend developer",
            "count": 1,
            "jobs": [{
                "id": "job_test-123",
                "title": "Junior Backend Developer",
                "company": "Example Product",
                "location": "Pune, India",
                "work_arrangement": "onsite",
                "experience_level": "entry",
                "salary_range": None,
                "source_url": "https://careers.example.test/jobs/123",
            }],
        }
    }
    results = _items(payload)
    assert len(results) == 1
    job = _normalized_job(results[0], "yubhub", "India")
    assert job is not None
    assert job["external_id"] == "job_test-123"
    assert job["source_url"] == "https://careers.example.test/jobs/123"
    assert job["experience_text"] == "entry-level"


def test_india_uses_jobicy_apac_filter_and_candidate_geo_is_not_assumed():
    profile = SimpleNamespace(
        location="Pune, Maharashtra, India",
        preferences={"preferred_locations": ["Pune"]},
    )
    assert _candidate_country(profile) == ("IN", "apac", "India")
    assert _jobicy_remote_countries("APAC", "India") == ["India"]
    assert _jobicy_remote_countries("Anywhere", "India") == ["anywhere"]
    assert _jobicy_remote_countries("Australia", "India") == ["australia"]
    assert _jobicy_remote_countries("Europe", "India") == ["europe"]


def test_yubhub_remote_eligibility_is_not_assumed_without_country_metadata():
    item = {
        "id": "remote-yb-1",
        "title": "Remote Backend Engineer",
        "company": "Example Remote Company",
        "location": "Remote",
        "work_arrangement": "remote",
        "source_url": "https://careers.example.test/jobs/remote-yb-1",
    }
    result = _normalized_job(item, "yubhub", "India")
    assert result is not None
    assert result["remote"] is True
    assert result["remote_countries"] == []


def test_indian_city_profile_uses_apac_jobicy_region():
    profile = SimpleNamespace(
        location="Pune, Maharashtra",
        preferences={"preferred_locations": ["Pune"]},
    )
    assert _candidate_country(profile) == ("IN", "apac", "India")


def test_country_detection_does_not_treat_us_inside_business_as_united_states():
    profile = SimpleNamespace(
        location="Business Bay, Dubai",
        preferences={"preferred_locations": ["Dubai"]},
    )
    assert _candidate_country(profile) == (None, None, None)


def test_jobicy_status_map_distinguishes_active_closed_and_unknown():
    payload = {
        "jobs": [
            {"id": 1001, "status": "active"},
            {"id": 1002, "status": "closed"},
            {"id": 1003, "status": "unknown"},
        ]
    }
    assert _jobicy_status_map(payload) == {
        "1001": "active",
        "1002": "closed",
        "1003": "unknown",
    }
