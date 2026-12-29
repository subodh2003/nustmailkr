import re
from typing import Any

from app.models import CandidateProfile, JobListing


BLOCKED_TERMS = (
    "forward deployed", "devops", "site reliability", "qa engineer", "quality assurance",
    "customer support", "technical support", "sales", "business development",
)
FRESHER_TERMS = (
    "fresher", "new grad", "graduate", "entry level", "entry-level", "0-1 year",
    "0 to 1 year", "intern", "internship", "junior",
)
ALLOWED_STATUSES = {
    "Discovered", "Under Review", "Shortlisted", "Contact Found", "Email Drafted",
    "Email Sent", "Applied", "Follow-up Due", "Interview", "Rejected", "No Response", "Closed",
}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", value.lower()).strip()


def evaluate_job(profile: CandidateProfile, job: JobListing) -> dict[str, Any]:
    title = _norm(job.title)
    description = _norm(f"{job.description} {job.experience_text or ''}")
    company = _norm(job.company_name)
    prefs = profile.preferences or {}
    excluded = {_norm(x) for x in prefs.get("excluded_companies", [])}
    is_pune = "pune" in _norm(job.location)
    min_monthly = int(prefs.get("minimum_monthly_inr", {}).get(
        "Pune" if is_pune else "other", 15000 if is_pune else 30000
    ))
    profile_skills = {_norm(x) for x in (profile.skills or [])}
    reasons: list[str] = []
    hard_reject = False
    unclear = False

    if any(term in title for term in map(_norm, BLOCKED_TERMS)):
        hard_reject = True
        reasons.append("Role is excluded by the candidate's software-development preferences.")
    elif not any(token in title for token in (
        "software engineer", "software developer", "backend", "systems engineer",
        "python developer", "c developer", "c c developer", "c c++ developer", "c++ developer", "infrastructure engineer",
        "networking engineer",
    )):
        hard_reject = True
        reasons.append("Role title does not match the preferred software-development roles.")

    if company in excluded or any(
        company.startswith(name) or name.startswith(company) for name in excluded if company
    ):
        hard_reject = True
        reasons.append("Company is on the candidate's applied-company exclusion list.")

    if job.bond_months is not None and (
        job.bond_months > 12 or (job.bond_penalty_inr is not None and job.bond_penalty_inr >= 100000)
    ):
        hard_reject = True
        reasons.append("Bond terms exceed the candidate's stated limits.")
    elif job.bond_months is None and job.bond_penalty_inr is None:
        reasons.append("Bond terms are not disclosed; verify before applying.")

    normalized_fresher_terms = tuple(map(_norm, FRESHER_TERMS))
    if job.min_experience_years is not None:
        experience_score = 100 if job.min_experience_years <= 0 else 0
        if job.min_experience_years > 0:
            hard_reject = True
            reasons.append(f"Requires at least {job.min_experience_years:g} years of experience.")
    elif any(term and term in description for term in normalized_fresher_terms):
        experience_score = 100
    else:
        experience_score = 0
        unclear = True
        reasons.append("Experience eligibility is unclear from the available listing.")

    education_text = _norm(job.education_text or job.description or "")
    if any(term in education_text for term in (
        "computer science", "computer applications", "computer engineering",
        "information technology", "related field", "any discipline",
        "bachelor degree", "bachelor s degree", "master degree", "master s degree",
    )):
        education_score = 100
    else:
        education_score = 0
        unclear = True
        reasons.append("Education eligibility is unclear or not stated in the available listing.")

    if job.remote:
        countries = [_norm(country) for country in (job.remote_countries or [])]
        if not countries:
            location_score = 0
            unclear = True
            reasons.append("Remote work eligibility from India is not confirmed.")
        elif any("india" in country for country in countries):
            location_score = 100
        else:
            location_score = 0
            hard_reject = True
            reasons.append("Remote eligibility does not include India.")
    else:
        loc = _norm(job.location)
        preferred = ("pune", "mumbai", "bengaluru", "bangalore", "vijayawada", "hyderabad")
        location_score = 100 if any(city in loc for city in preferred) else 0
        if location_score == 0:
            hard_reject = True
            reasons.append("On-site location is outside the candidate's preferred cities.")

    req_skills = {_norm(skill) for skill in (job.required_skills or [])}
    matched = {
        skill for skill in req_skills
        if any(skill in candidate or candidate in skill for candidate in profile_skills)
    }
    missing = sorted(req_skills - matched)
    skill_score = 100 if not req_skills else round(100 * len(matched) / len(req_skills))

    compensation = (
        job.stipend_monthly_inr if job.stipend_monthly_inr is not None
        else job.salary_min_monthly_inr
    )
    salary_score = 70 if compensation is None else (100 if compensation >= min_monthly else 0)
    if compensation is not None and compensation < min_monthly:
        hard_reject = True
        reasons.append(f"Published monthly compensation is below the ₹{min_monthly:,} minimum.")
    elif compensation is None:
        reasons.append("Compensation is undisclosed; confirm it before applying.")

    breakdown = {
        "technical_skill": round(skill_score * 0.35),
        "education": round(education_score * 0.15),
        "experience": round(experience_score * 0.15),
        "location": round(location_score * 0.20),
        "compensation": round(salary_score * 0.15),
    }
    score = min(100, sum(breakdown.values()))

    if not job.active:
        hard_reject = True
        reasons.append("Vacancy is marked inactive.")
    if hard_reject:
        status = "rejected"
    elif unclear:
        status = "unclear"
    else:
        status = "eligible" if score >= 60 else "rejected"
        if status == "rejected":
            reasons.append("Overall compatibility score is below 60.")

    return {
        "score": score, "status": status, "breakdown": breakdown,
        "reasons": reasons, "missing_skills": missing,
    }
