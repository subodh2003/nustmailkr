from types import SimpleNamespace

from app.services.matching import evaluate_job


def profile():
    return SimpleNamespace(
        skills=["Python", "FastAPI", "PostgreSQL", "Go"],
        education=[{"degree": "M.Sc. Computer Science", "institution": "SPPU"}],
        total_experience_years=0,
        preferences={
            "preferred_roles": ["Backend Developer", "Software Engineer", "C/C++ Developer"],
            "preferred_locations": ["Pune", "Mumbai", "Bangalore", "Vijayawada"],
            "work_modes": ["onsite", "hybrid", "remote"],
            "minimum_monthly_inr": {"Pune": 15000, "other": 30000},
            "max_bond_months": 12,
            "max_bond_penalty_inr": 99999,
            "max_posting_age_days": 0,
            "excluded_companies": ["Already Applied Co"],
        },
    )


def job(**overrides):
    data = {
        "title": "Backend Developer",
        "company_name": "Product Company",
        "location": "Pune, India",
        "remote": False,
        "remote_countries": [],
        "description": "Fresher role for new graduate candidates. Computer Science degree.",
        "experience_text": "Fresher, 0-1 year",
        "min_experience_years": 0,
        "education_text": "Masters in Computer Science or related field",
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "salary_min_monthly_inr": 25000,
        "stipend_monthly_inr": None,
        "bond_months": 0,
        "bond_penalty_inr": 0,
        "active": True,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def test_matching_role_is_eligible():
    result = evaluate_job(profile(), job())
    assert result["status"] == "eligible"
    assert result["score"] == 100


def test_unclear_experience_or_education_never_becomes_eligible():
    result = evaluate_job(
        profile(), job(experience_text=None, min_experience_years=None,
                       description="Backend APIs", education_text=None)
    )
    assert result["status"] == "unclear"
    assert any("Experience eligibility is unclear" in reason for reason in result["reasons"])
    assert any("Education eligibility is unclear" in reason for reason in result["reasons"])


def test_remote_roles_without_india_eligibility_are_unclear():
    result = evaluate_job(profile(), job(remote=True, remote_countries=[], location="Remote", salary_min_monthly_inr=35000))
    assert result["status"] == "unclear"


def test_remote_roles_not_available_in_india_are_rejected():
    result = evaluate_job(profile(), job(remote=True, remote_countries=["US", "UK"], location="Remote"))
    assert result["status"] == "rejected"


def test_bond_over_candidate_limit_is_rejected():
    result = evaluate_job(profile(), job(bond_months=18))
    assert result["status"] == "rejected"


def test_bond_penalty_at_candidate_limit_is_rejected():
    result = evaluate_job(profile(), job(bond_months=12, bond_penalty_inr=100000))
    assert result["status"] == "rejected"


def test_applied_company_is_rejected():
    result = evaluate_job(profile(), job(company_name="Already Applied Co"))
    assert result["status"] == "rejected"


def test_undisclosed_compensation_stays_unclear_by_default():
    result = evaluate_job(profile(), job(salary_min_monthly_inr=None))
    assert result["status"] == "unclear"
    assert any("Compensation is undisclosed" in reason for reason in result["reasons"])


def test_compensation_below_pune_minimum_is_rejected():
    result = evaluate_job(profile(), job(salary_min_monthly_inr=14000))
    assert result["status"] == "rejected"


def test_other_city_uses_higher_minimum():
    result = evaluate_job(profile(), job(location="Mumbai, India", salary_min_monthly_inr=25000))
    assert result["status"] == "rejected"


def test_non_development_role_is_rejected():
    result = evaluate_job(profile(), job(title="QA Engineer"))
    assert result["status"] == "rejected"


def test_configured_role_and_location_filters_are_account_specific():
    candidate = profile()
    candidate.preferences = {**candidate.preferences, "preferred_roles": ["Python Developer"], "preferred_locations": ["Pune"]}
    assert evaluate_job(candidate, job(title="Backend Developer"))["status"] == "rejected"
    assert evaluate_job(candidate, job(title="Python Developer", location="Mumbai, India"))["status"] == "rejected"


def test_on_site_role_outside_preferred_cities_is_rejected():
    result = evaluate_job(profile(), job(location="Chennai, India"))
    assert result["status"] == "rejected"


def test_c_plus_plus_developer_is_supported():
    result = evaluate_job(profile(), job(title="C/C++ Developer"))
    assert result["status"] == "eligible"


def test_missing_structured_required_skills_is_unclear():
    result = evaluate_job(profile(), job(required_skills=[]))
    assert result["status"] == "unclear"
    assert result["breakdown"]["technical_skill"] == 0
    assert any("Required skills are not available" in reason for reason in result["reasons"])


def test_junior_or_entry_level_label_alone_is_unclear():
    candidate = profile()
    result = evaluate_job(candidate, job(
        title="Junior Backend Developer",
        description="Entry-level backend role.",
        experience_text="Junior",
        min_experience_years=None,
    ))
    assert result["status"] == "unclear"


def test_jobicy_availability_unknown_is_unclear():
    result = evaluate_job(
        profile(),
        job(source_kind="jobicy", last_verified_at=None),
    )
    assert result["status"] == "unclear"
    assert any("availability" in reason.lower() for reason in result["reasons"])


def test_senior_roles_are_rejected_for_fresher_candidates():
    for title in (
        "Senior Software Engineer",
        "Software Engineer II, Backend",
        "Cloud Engineering Manager",
        "Principal Python Developer",
    ):
        result = evaluate_job(profile(), job(title=title, experience_text="5+ years"))
        assert result["status"] == "rejected"
        assert any("senior" in reason.lower() or "above the fresher" in reason.lower() for reason in result["reasons"])


def test_text_only_experience_requirement_is_enforced():
    result = evaluate_job(
        profile(),
        job(min_experience_years=None, experience_text="2-4 years of experience"),
    )
    assert result["status"] == "rejected"
    assert any("the listing requires 2." in reason.lower() for reason in result["reasons"])


def test_salesforce_company_name_does_not_trigger_sales_role_filter():
    result = evaluate_job(profile(), job(title="Software Engineer", company_name="Salesforce"))
    assert result["status"] == "eligible"
