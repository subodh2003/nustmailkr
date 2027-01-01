import re
from datetime import datetime, timezone
from typing import Any

from app.models import CandidateProfile, JobListing


BLOCKED_TERMS = (
    "forward deployed", "devops", "site reliability", "qa engineer",
    "quality assurance", "customer support", "technical support",
    "sales", "business development",
)
DEFAULT_ROLE_TERMS = (
    "software engineer", "software developer", "backend", "systems engineer",
    "python developer", "c developer", "c c developer", "c++ developer",
    "infrastructure engineer", "networking engineer",
)
FRESHER_TERMS = (
    "fresher", "fresh graduate", "new grad", "new graduate",
    "no experience", "zero experience", "0 years", "0 year",
    "0-1 year", "0 to 1 year", "intern", "internship",
)
SENIORITY_TERMS = (
    "senior", "staff", "principal", "lead", "manager", "director",
    "vice president", "vp", "head of", "architect", "expert", "smts",
    "mid level", "mid senior", "experienced professional",
)
ALLOWED_STATUSES = {
    "Discovered", "Under Review", "Shortlisted", "Contact Found", "Email Drafted",
    "Email Sent", "Applied", "Follow-up Due", "Interview", "Rejected", "No Response", "Closed",
}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9+#.]+", " ", str(value).lower()).strip()


def _has_phrase(text: str, phrase: str) -> bool:
    return f" {phrase.strip()} " in f" {text.strip()} "


def _explicit_minimum_experience(text: str) -> float | None:
    raw_text = re.sub(r"\\s+", " ", str(text or "").lower()).strip()
    if not raw_text:
        return None
    patterns = (
        r"\b(?:at least|minimum(?: of)?|requires?|requiring)\s+(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b",
        r"\b(\d+(?:\.\d+)?)\s*(?:[+]|plus)?\s*(?:-|to)\s*\d+(?:\.\d+)?\s*(?:years?|yrs?)\b",
        r"\b(\d+(?:\.\d+)?)\s*(?:[+]|plus)?\s*(?:years?|yrs?)\s+(?:of\s+)?experience\b",
    )
    for pattern in patterns:
        match = re.search(pattern, raw_text)
        if match:
            return float(match.group(1))
    return None


def _list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple, set)):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _education_text(education: Any) -> str:
    if not isinstance(education, list):
        return ""
    values: list[str] = []
    for item in education:
        if isinstance(item, dict):
            values.extend(str(value) for value in item.values() if value)
        elif item:
            values.append(str(item))
    return _norm(" ".join(values))


def _canonical_country(value: str) -> str:
    normalized = _norm(value)
    aliases = {
        "in": "india", "us": "united states", "usa": "united states",
        "gb": "united kingdom", "uk": "united kingdom",
        "ca": "canada", "au": "australia", "de": "germany", "fr": "france",
        "sg": "singapore",
    }
    return aliases.get(normalized, normalized)


def _candidate_country(profile: CandidateProfile, prefs: dict[str, Any]) -> str | None:
    explicit = _canonical_country(str(prefs.get("country") or ""))
    if explicit:
        return explicit
    raw = _norm(" ".join([
        str(getattr(profile, "location", "") or ""),
        " ".join(_list(prefs.get("preferred_locations"))),
    ]))
    aliases = {
        "india": ("india", "pune", "mumbai", "bengaluru", "bangalore", "vijayawada",
                  "ahilyanagar", "newasa", "hyderabad", "chennai", "delhi", "noida",
                  "gurugram", "gurgaon", "kolkata", "kochi", "ahmedabad"),
        "united states": ("united states", "usa"),
        "united kingdom": ("united kingdom", "uk", "great britain"),
        "canada": ("canada",),
        "australia": ("australia",),
        "germany": ("germany",),
        "france": ("france",),
        "singapore": ("singapore",),
    }
    for country, terms in aliases.items():
        if any(_norm(term) in raw for term in terms):
            return country
    return None


def _minimum_monthly(prefs: dict[str, Any], location: str) -> int:
    configured = prefs.get("minimum_monthly_inr", {})
    if not isinstance(configured, dict):
        return max(0, int(configured or 0))
    normalized_location = _norm(location)
    for city, amount in configured.items():
        if city not in {"default", "other"} and _norm(city) in normalized_location:
            return max(0, int(amount or 0))
    if "other" in configured:
        return max(0, int(configured["other"] or 0))
    return max(0, int(configured.get("default", 0) or 0))


def _eligible_education(profile: CandidateProfile, job: JobListing, required: str) -> tuple[int, bool, str | None]:
    normalized = _norm(required)
    if not normalized:
        return 0, True, "Education eligibility is not stated in the available listing."
    if any(term in normalized for term in ("any discipline", "any degree", "no degree required")):
        return 100, False, None

    candidate = _education_text(getattr(profile, "education", []))
    if not candidate:
        return 0, True, "Candidate education is incomplete; degree eligibility needs verification."

    aliases = {
        "computer science": ("computer science", "computer applications", "software engineering"),
        "information technology": ("information technology", "information systems"),
        "master": ("master", "m.sc", "msc", "mca", "m.tech", "m.e"),
        "bachelor": ("bachelor", "b.sc", "bsc", "b.e", "b.tech", "undergraduate"),
    }
    fields = [key for key in aliases if key in normalized]
    if not fields:
        return 0, True, "Education eligibility is unclear because the requirement could not be interpreted from the available listing."
    degree_levels = [key for key in ("master", "bachelor") if key in fields]
    field_requirements = [key for key in fields if key not in {"master", "bachelor"}]
    level_matches = not degree_levels or any(
        any(alias in candidate for alias in aliases[level]) for level in degree_levels
    )
    field_matches = all(
        any(alias in candidate for alias in aliases[field]) for field in field_requirements
    )
    if not level_matches or not field_matches:
        return 0, True, "The candidate's listed education does not clearly match the stated degree requirement."
    return 100, False, None


def evaluate_job(profile: CandidateProfile, job: JobListing) -> dict[str, Any]:
    title = _norm(job.title)
    description = _norm(f"{job.description} {job.experience_text or ''}")
    company = _norm(job.company_name)
    prefs = profile.preferences if isinstance(profile.preferences, dict) else {}
    reasons: list[str] = []
    hard_reject = False
    unclear = False

    blocked = tuple(map(_norm, BLOCKED_TERMS))
    preferred_roles = tuple(map(_norm, _list(prefs.get("preferred_roles")))) or tuple(map(_norm, DEFAULT_ROLE_TERMS))
    excluded = {_norm(x) for x in _list(prefs.get("excluded_companies")) + _list(prefs.get("previously_applied_companies"))}
    locations = [_norm(x) for x in _list(prefs.get("preferred_locations"))]
    work_modes = {_norm(x) for x in _list(prefs.get("work_modes"))}
    if not work_modes:
        work_modes = {"onsite", "hybrid", "remote"}

    if any(_has_phrase(title, term) for term in blocked):
        hard_reject = True
        reasons.append("This role category is excluded by the candidate's filters.")
    elif not any(_has_phrase(title, term) for term in preferred_roles):
        hard_reject = True
        reasons.append("The role title does not match the candidate's selected role families.")

    seniority_text = _norm(f"{job.title} {getattr(job, 'experience_text', '') or ''}")
    seniority_pattern = r"\b(?:engineer|developer|specialist)\s+(?:ii|iii|iv|2|3|4)\b"
    if any(_has_phrase(seniority_text, term) for term in map(_norm, SENIORITY_TERMS)) or re.search(seniority_pattern, seniority_text):
        hard_reject = True
        reasons.append("The listing is marked senior, experienced or above the fresher level.")

    if company in excluded or any(
        company.startswith(name) or name.startswith(company) for name in excluded if company
    ):
        hard_reject = True
        reasons.append("Company is on the candidate's excluded or previously applied list.")

    location_text = _norm(job.location)
    job_text = _norm(f"{job.location} {job.description}")
    if job.remote:
        work_mode = "remote"
        countries = [_canonical_country(country) for country in (job.remote_countries or [])]
        candidate_country = _candidate_country(profile, prefs)
        if not countries or not candidate_country:
            unclear = True
            location_score = 0
            reasons.append("Remote work eligibility from the candidate's country is not confirmed.")
        elif candidate_country in countries or any(
            country in {"anywhere", "worldwide", "global", "all countries"}
            for country in countries
        ):
            location_score = 100
        else:
            hard_reject = True
            location_score = 0
            reasons.append(f"Remote eligibility does not include {candidate_country.title()}.")
    elif "hybrid" in job_text:
        work_mode = "hybrid"
        location_score = 100
    else:
        work_mode = "onsite"
        location_score = 100

    if work_mode not in work_modes:
        hard_reject = True
        reasons.append(f"{work_mode.title()} work is not enabled in the candidate's filters.")

    if locations and work_mode != "remote" and not any(city in location_text for city in locations):
        hard_reject = True
        location_score = 0
        reasons.append("The job location is outside the candidate's selected locations.")

    max_experience = prefs.get("max_required_experience_years")
    required_experience = getattr(job, "min_experience_years", None)
    candidate_experience = getattr(profile, "total_experience_years", None)
    text_experience = _explicit_minimum_experience(
        f"{getattr(job, 'experience_text', '') or ''} {getattr(job, 'description', '') or ''}"
    )
    if text_experience is not None:
        required_experience = max(required_experience or 0, text_experience)
    if required_experience is not None:
        if candidate_experience is None:
            unclear = True
            experience_score = 0
            reasons.append("Candidate experience is not provided; confirm experience eligibility.")
        else:
            if max_experience is not None and required_experience > float(max_experience):
                hard_reject = True
                reasons.append(f"The listing requires {required_experience:g} years, above the candidate's configured experience limit.")
            if candidate_experience < required_experience:
                hard_reject = True
                reasons.append(f"The candidate has {candidate_experience:g} years; the listing requires {required_experience:g}.")
            experience_score = 100 if not hard_reject else 0
    elif any(term in description for term in map(_norm, FRESHER_TERMS)):
        experience_score = 100
    else:
        experience_score = 0
        unclear = True
        reasons.append("Experience eligibility is unclear from the available listing.")

    education_score, education_unclear, education_reason = _eligible_education(
        profile, job, getattr(job, "education_text", None) or getattr(job, "description", "") or ""
    )
    if education_unclear:
        unclear = True
    if education_reason:
        reasons.append(education_reason)

    profile_skills = {_norm(x) for x in _list(getattr(profile, "skills", []))}
    req_skills = {_norm(skill) for skill in _list(getattr(job, "required_skills", []))}
    matched = {
        skill for skill in req_skills
        if any(skill in candidate or candidate in skill for candidate in profile_skills)
    }
    missing = sorted(req_skills - matched)
    if not req_skills:
        skill_score = 0
        unclear = True
        reasons.append("Required skills are not available in the structured job data.")
    elif not profile_skills:
        skill_score = 0
        unclear = True
        reasons.append("Candidate skills are incomplete; technical fit needs review.")
    else:
        skill_score = round(100 * len(matched) / len(req_skills))

    minimum = _minimum_monthly(prefs, job.location)
    compensation = (
        getattr(job, "stipend_monthly_inr", None)
        if getattr(job, "stipend_monthly_inr", None) is not None
        else getattr(job, "salary_min_monthly_inr", None)
    )
    if compensation is None:
        salary_score = 0
        if getattr(job, "compensation_disclosed", False):
            unclear = True
            reasons.append("Compensation is disclosed but cannot be safely compared with the INR minimum.")
        elif not prefs.get("allow_undisclosed_compensation", False):
            unclear = True
            reasons.append("Compensation is undisclosed; confirm it before applying.")
        else:
            salary_score = 70
    elif compensation < minimum:
        salary_score = 0
        hard_reject = True
        reasons.append(f"Published monthly compensation is below the configured ₹{minimum:,} minimum.")
    else:
        salary_score = 100

    max_bond_months = prefs.get("max_bond_months")
    max_bond_penalty = prefs.get("max_bond_penalty_inr")
    bond_months = getattr(job, "bond_months", None)
    bond_penalty = getattr(job, "bond_penalty_inr", None)
    if bond_months is None and bond_penalty is None:
        if not prefs.get("allow_undisclosed_bond", False):
            unclear = True
            reasons.append("Bond terms are not disclosed; verify before applying.")
    else:
        if max_bond_months is not None and bond_months is not None and bond_months > int(max_bond_months):
            hard_reject = True
            reasons.append("Bond duration exceeds the candidate's configured limit.")
        if max_bond_penalty is not None and bond_penalty is not None and bond_penalty > int(max_bond_penalty):
            hard_reject = True
            reasons.append("Bond penalty exceeds the candidate's configured limit.")
        if bond_months and bond_months > 0 and bond_penalty is None and not prefs.get("allow_undisclosed_bond", False):
            unclear = True
            reasons.append("The bond duration is listed, but its penalty is not disclosed.")

    max_posting_age = int(prefs.get("max_posting_age_days", 14) or 0)
    published_at = getattr(job, "published_at", None)
    if max_posting_age > 0:
        if published_at is None:
            unclear = True
            reasons.append("The posting date is not available, so the listing's age cannot be verified.")
        else:
            published = published_at if published_at.tzinfo else published_at.replace(tzinfo=timezone.utc)
            age_days = (datetime.now(timezone.utc) - published.astimezone(timezone.utc)).total_seconds() / 86400
            if age_days > max_posting_age:
                hard_reject = True
                reasons.append(f"The opening is older than the {max_posting_age}-day posting window.")

    breakdown = {
        "technical_skill": round(skill_score * 0.35),
        "education": round(education_score * 0.15),
        "experience": round(experience_score * 0.15),
        "location": round(location_score * 0.20),
        "compensation": round(salary_score * 0.15),
    }
    score = min(100, sum(breakdown.values()))
    if not getattr(job, "active", True):
        hard_reject = True
        reasons.append("Vacancy is marked inactive.")
    elif getattr(job, "source_kind", "") == "jobicy" and getattr(job, "last_verified_at", None) is None:
        unclear = True
        reasons.append("Jobicy could not confirm the listing's availability; verify the source before applying.")
    elif getattr(job, "source_kind", "") == "jobicy" and getattr(job, "last_verified_at", None) is None:
        unclear = True
        reasons.append("Jobicy could not confirm the listing's availability; verify the source before applying.")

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
