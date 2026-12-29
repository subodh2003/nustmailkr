from types import SimpleNamespace

from app.services.matching import evaluate_job


def profile():
    return SimpleNamespace(
        skills=["Python", "FastAPI", "PostgreSQL", "Go"],
        preferences={
            "preferred_roles": ["Backend Developer", "Software Engineer"],
            "minimum_monthly_inr": {"Pune": 15000, "other": 30000},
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
        "education_text": "Bachelors or Masters in Computer Science or related field",
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
        "salary_min_monthly_inr": 25000,
        "stipend_monthly_inr": None,
        "bond_months": None,
        "bond_penalty_inr": None,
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


def test_compensation_below_pune_minimum_is_rejected():
    result = evaluate_job(profile(), job(salary_min_monthly_inr=14000))
    assert result["status"] == "rejected"


def test_other_city_uses_higher_minimum():
    result = evaluate_job(profile(), job(location="Mumbai, India", salary_min_monthly_inr=25000))
    assert result["status"] == "rejected"


def test_non_development_role_is_rejected():
    result = evaluate_job(profile(), job(title="QA Engineer"))
    assert result["status"] == "rejected"


def test_on_site_role_outside_preferred_cities_is_rejected():
    result = evaluate_job(profile(), job(location="Chennai, India"))
    assert result["status"] == "rejected"


def test_c_plus_plus_developer_is_supported():
    result = evaluate_job(profile(), job(title="C/C++ Developer"))
    assert result["status"] == "eligible"
