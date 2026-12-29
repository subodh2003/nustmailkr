from __future__ import annotations

import hashlib
import html
import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote, urlparse

import httpx

from app.models import CandidateProfile
from app.services.sources import parse_datetime

YUBHUB_SEARCH_URL = "https://api.yubhub.co/search"
YUBHUB_DETAIL_URL = "https://api.yubhub.co/stats/job"
JOBICY_JOBS_URL = "https://jobicy.com/api/jobs"
JOBICY_STATUS_URL = "https://jobicy.com/api/jobs/status"
CACHE_TTL_SECONDS = 3600
_CACHE: dict[str, tuple[float, Any]] = {}
DEFAULT_DISCOVERY_ROLES = ("software engineer", "backend developer", "python developer")

_COUNTRY_MAP = {
    "india": ("IN", "apac", "India"),
    "united states": ("US", "usa", "United States"),
    "usa": ("US", "usa", "United States"),
    "us": ("US", "usa", "United States"),
    "united kingdom": ("GB", "europe", "United Kingdom"),
    "uk": ("GB", "europe", "United Kingdom"),
    "canada": ("CA", "canada", "Canada"),
    "australia": ("AU", "apac", "Australia"),
    "germany": ("DE", "europe", "Germany"),
    "france": ("FR", "europe", "France"),
    "singapore": ("SG", "apac", "Singapore"),
}
_INDIA_CITIES = (
    "pune", "mumbai", "bengaluru", "bangalore", "vijayawada", "hyderabad",
    "ahilyanagar", "newasa", "chennai", "delhi", "noida", "gurugram",
    "gurgaon", "kolkata", "kochi", "thiruvananthapuram", "ahmedabad",
)

def _clean(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("name") or value.get("label") or value.get("value") or ""
    if isinstance(value, list):
        return ", ".join(part for part in (_clean(item) for item in value) if part)
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    return re.sub(r"\s+", " ", text).strip()


def _pick(item: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = item.get(key)
        if value not in (None, "", [], {}):
            return value
    return None


def _items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("jobs", "results", "items", "data"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
        if isinstance(value, dict):
            nested = _items(value)
            if nested:
                return nested
    return []


def _skills(value: Any) -> list[str]:
    if isinstance(value, dict):
        value = value.get("required") or value.get("requiredSkills") or value.get("must_have") or []
    if isinstance(value, str):
        value = re.split(r"[,;\n|]", value)
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(
        _clean(item) for item in value if _clean(item)
    ))


def _candidate_country(profile: CandidateProfile) -> tuple[str | None, str | None, str | None]:
    prefs = profile.preferences if isinstance(profile.preferences, dict) else {}
    preferred_locations = prefs.get("preferred_locations")
    if not isinstance(preferred_locations, (list, tuple, set)):
        preferred_locations = []
    raw = " ".join([
        str(profile.location or ""),
        " ".join(str(item) for item in preferred_locations if item),
        str(prefs.get("country") or ""),
    ]).lower()
    normalized_raw = re.sub(r"[^a-z0-9]+", " ", raw).strip()
    for country, (code, slug, label) in _COUNTRY_MAP.items():
        pattern = rf"\b{re.escape(country)}\b"
        if re.search(pattern, normalized_raw):
            return code, slug, label
    if any(city in raw for city in _INDIA_CITIES):
        return "IN", "apac", "India"
    return None, None, None


def _role_terms(profile: CandidateProfile) -> list[str]:
    prefs = profile.preferences if isinstance(profile.preferences, dict) else {}
    configured = prefs.get("preferred_roles")
    roles = configured if isinstance(configured, list) else []
    cleaned = list(dict.fromkeys(
        _clean(role)[:80] for role in roles if _clean(role)
    ))
    return (cleaned or list(DEFAULT_DISCOVERY_ROLES))[:3]


def _optional_number(value: Any, *, integer: bool = False) -> int | float | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if integer else number


def _money_monthly(item: dict[str, Any]) -> tuple[int | None, bool]:
    direct = _pick(item, "salary_min_monthly_inr", "stipend_monthly_inr")
    if direct is not None:
        try:
            return max(0, int(float(direct))), True
        except (TypeError, ValueError):
            return None, True

    salary_min = _pick(item, "salaryMin", "salary_min", "salary_minimum", "min_salary")
    salary = item.get("salary")
    if salary_min is None and isinstance(salary, dict):
        salary_min = _pick(salary, "min", "minimum", "salaryMin")
    if salary_min is None:
        return None, False
    currency = _clean(_pick(item, "salaryCurrency", "salary_currency", "currency") or
                       (salary.get("currency") if isinstance(salary, dict) else "")).upper()
    period = _clean(_pick(item, "salaryPeriod", "salary_period", "period") or
                    (salary.get("period") if isinstance(salary, dict) else "")).lower()
    try:
        amount = float(salary_min)
    except (TypeError, ValueError):
        return None, True
    if currency not in {"INR", "₹", "RS", "RUPEE", "RUPEES"}:
        return None, True
    if period in {"year", "yearly", "annual", "annually", "per year", "p.a."}:
        amount /= 12
    elif period not in {"month", "monthly", "per month"}:
        return None, True
    return max(0, round(amount)), True


def _jobicy_remote_countries(job_geo: str, candidate_country: str | None) -> list[str]:
    if not candidate_country:
        return []
    normalized = _clean(job_geo).lower()
    compact = re.sub(r"[^a-z]+", " ", normalized).strip()
    if any(term in compact for term in ("anywhere", "worldwide", "global", "any country")):
        return ["anywhere"]

    aliases = {
        "india": ("india",),
        "united states": ("united states", "usa", "u s"),
        "united kingdom": ("united kingdom", "uk", "great britain"),
        "canada": ("canada",),
        "australia": ("australia",),
        "germany": ("germany",),
        "france": ("france",),
        "singapore": ("singapore",),
    }
    for country, terms in aliases.items():
        if any(re.search(rf"\b{re.escape(term)}\b", compact) for term in terms):
            return [country]

    regions = {
        "india": ("apac", "asia", "asia pacific", "asia pacific region"),
        "australia": ("apac", "asia pacific", "asia pacific region"),
        "singapore": ("apac", "asia pacific", "asia pacific region"),
        "united kingdom": ("europe", "emea"),
        "germany": ("europe", "emea"),
        "france": ("europe", "emea"),
        "united states": ("north america",),
        "canada": ("north america",),
    }
    if any(term in compact for term in regions.get(candidate_country.lower(), ())):
        return [candidate_country]
    return [normalized] if normalized else []


def _normalized_job(item: dict[str, Any], provider: str, candidate_country: str | None) -> dict[str, Any] | None:
    if provider == "jobicy":
        title = _clean(_pick(item, "jobTitle", "title"))
        company = _clean(_pick(item, "companyName", "company", "employer"))
        url = _clean(_pick(item, "url", "jobUrl", "apply_url"))
        location = _clean(_pick(item, "jobGeo", "location")) or "Remote location not disclosed"
        description = _clean(_pick(item, "jobDescription", "description", "jobExcerpt"))
        remote = True
        remote_countries = _jobicy_remote_countries(location, candidate_country)
        employment = _clean(_pick(item, "jobType", "employment_type"))
        experience = _clean(_pick(item, "jobLevel", "experience_level", "level"))
        published = _pick(item, "pubDate", "published_at", "datePosted")
        external_id = _clean(_pick(item, "id", "jobId")) or ""
        skills = _skills(_pick(item, "requiredSkills", "required_skills", "skills_required"))
        education = _clean(_pick(item, "educationRequirements", "education_text", "qualification"))
    else:
        title = _clean(_pick(item, "title", "job_title", "position"))
        company = _clean(_pick(item, "company", "company_name", "employer", "companyName"))
        url = _clean(_pick(item, "source_url", "application_url", "apply_url", "applyUrl", "url", "job_url", "jobUrl"))
        location = _clean(_pick(item, "location", "job_location", "city")) or "Not disclosed"
        description = _clean(_pick(item, "description", "job_description", "content", "summary"))
        arrangement = _clean(_pick(item, "work_arrangement", "arrangement", "workplace_type")).lower()
        remote = "remote" in arrangement or bool(item.get("remote"))
        remote_countries = _skills(_pick(item, "remote_countries", "remoteCountries"))
        employment = _clean(_pick(item, "employment_type", "job_type", "type"))
        experience = _clean(_pick(item, "experience_level", "seniority", "level"))
        if experience.lower() == "entry":
            experience = "entry-level"
        elif experience.lower() == "mid":
            experience = "mid-level"
        published = _pick(item, "published_at", "publishedAt", "datePosted", "pubDate")
        external_id = _clean(_pick(item, "id", "job_id", "external_id")) or ""
        skills_value = _pick(item, "required_skills", "requiredSkills", "skills_required")
        if skills_value is None and isinstance(item.get("skills"), dict):
            skills_value = item["skills"].get("required")
        skills = _skills(skills_value)
        education = _clean(_pick(item, "education_requirements", "education_text", "degree_requirements", "qualification"))

    if not title or not company or not url or urlparse(url).scheme not in {"http", "https"}:
        return None
    if not external_id:
        external_id = hashlib.sha256(url.encode()).hexdigest()[:32]
    salary_min, salary_disclosed = _money_monthly(item)
    if provider == "yubhub" and salary_min is None and _pick(item, "salary_range", "salaryRange"):
        salary_disclosed = True
    published_at = parse_datetime(published if isinstance(published, (str, datetime)) else None)
    return {
        "source_kind": provider,
        "source_board": provider,
        "external_id": external_id,
        "title": title[:300],
        "company_name": company[:240],
        "location": location[:300],
        "remote": remote,
        "remote_countries": remote_countries,
        "employment_type": employment[:80] or None,
        "experience_text": experience or None,
        "min_experience_years": _optional_number(_pick(item, "min_experience_years", "minimum_experience_years")),
        "education_text": education or None,
        "required_skills": skills,
        "salary_min_monthly_inr": salary_min,
        "stipend_monthly_inr": None,
        "compensation_disclosed": salary_disclosed,
        "bond_months": _optional_number(_pick(item, "bond_months", "bondMonths"), integer=True),
        "bond_penalty_inr": _optional_number(_pick(item, "bond_penalty_inr", "bondPenaltyInr"), integer=True),
        "published_at": published_at,
        "description": description[:30000],
        "source_url": url[:1000],
        "active": True,
    }


def _detail_item(payload: Any) -> dict[str, Any]:
    node = payload
    for _ in range(4):
        if not isinstance(node, dict):
            return {}
        child = next(
            (node[key] for key in ("job", "data", "result") if isinstance(node.get(key), dict)),
            None,
        )
        if child is None:
            return node
        node = child
    return node if isinstance(node, dict) else {}


def _jobicy_status_map(payload: Any) -> dict[str, str]:
    if not isinstance(payload, dict):
        return {}
    jobs = payload.get("jobs")
    if not isinstance(jobs, list):
        return {}
    return {
        str(item.get("id")): str(item.get("status", "")).strip().lower()
        for item in jobs
        if isinstance(item, dict) and item.get("id") is not None
    }


def _cache_key(url: str, params: dict[str, Any]) -> str:
    return url + "?" + "&".join(f"{key}={params[key]}" for key in sorted(params))


async def _get_json(
    client: httpx.AsyncClient, url: str, params: dict[str, Any],
    *, cache_ttl: int = CACHE_TTL_SECONDS,
) -> Any:
    key = _cache_key(url, params)
    cached = _CACHE.get(key)
    now = time.monotonic()
    if cached and now - cached[0] < cache_ttl:
        return cached[1]
    response = await client.get(url, params=params)
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and payload.get("success") is False:
        raise ValueError(_clean(payload.get("error")) or "Public job search failed.")
    _CACHE[key] = (now, payload)
    if len(_CACHE) > 128:
        oldest = min(_CACHE, key=lambda item: _CACHE[item][0])
        _CACHE.pop(oldest, None)
    return payload


async def discover_public_jobs(profile: CandidateProfile) -> dict[str, Any]:
    """Search public no-key job APIs; never sends credentials or purchases direct-link access."""
    roles = _role_terms(profile)
    country_code, country_slug, candidate_country = _candidate_country(profile)
    prefs = profile.preferences if isinstance(profile.preferences, dict) else {}
    configured_modes = prefs.get("work_modes")
    if not isinstance(configured_modes, (list, tuple, set)):
        configured_modes = []
    work_modes = [str(item).strip().lower() for item in configured_modes if item]
    allow_remote = not work_modes or "remote" in work_modes
    records: list[dict[str, Any]] = []
    source_results: list[dict[str, Any]] = []
    headers = {"Accept": "application/json", "User-Agent": "NustMail/0.1 (public job discovery)"}

    async with httpx.AsyncClient(timeout=20, follow_redirects=True, headers=headers) as client:
        yubhub_count = 0
        yubhub_errors: list[str] = []
        for role in roles:
            params: dict[str, Any] = {"q": role, "perPage": 30, "page": 1}
            if country_code:
                params["country"] = country_code
            try:
                payload = await _get_json(client, YUBHUB_SEARCH_URL, params)
                batch = [
                    normalized for item in _items(payload)
                    if (normalized := _normalized_job(item, "yubhub", candidate_country))
                ]
                records.extend(batch)
                yubhub_count += len(batch)
            except (httpx.HTTPError, ValueError) as exc:
                yubhub_errors.append(type(exc).__name__)
        # Search results contain employer URLs and metadata; enrich a small top slice
        # with the public full-job endpoint where available.
        enriched = 0
        for job in [item for item in records if item["source_kind"] == "yubhub"][:10]:
            try:
                detail_payload = await _get_json(
                    client, f"{YUBHUB_DETAIL_URL}/{quote(job['external_id'], safe='')}", {}
                )
                detail = _detail_item(detail_payload)
                if detail:
                    merged = {**detail, **{
                        key: value for key, value in job.items()
                        if value not in (None, "", [], {})
                    }}
                    normalized = _normalized_job(merged, "yubhub", candidate_country)
                    if normalized:
                        for key, value in normalized.items():
                            if value not in (None, "", [], {}):
                                job[key] = value
                    enriched += 1
            except (httpx.HTTPError, ValueError):
                continue

        source_results.append({
            "source": "YubHub", "fetched": yubhub_count,
            "enriched": enriched,
            "status": "available" if not yubhub_errors else ("partial" if yubhub_count else "unavailable"),
            "detail": ", ".join(dict.fromkeys(yubhub_errors)) or None,
            "attribution": "Data by YubHub (https://yubhub.co)",
        })

        if allow_remote:
            geo = country_slug or "anywhere"
            tag_terms = [role[:60] for role in roles if len(role.strip()) >= 2][:2]
            params = {"count": 100, "geo": geo, "order": "newest"}
            if tag_terms:
                params["tag"] = ",".join(tag_terms)[:140]
            try:
                payload = await _get_json(client, JOBICY_JOBS_URL, params)
                batch = [
                    normalized for item in _items(payload)
                    if (normalized := _normalized_job(item, "jobicy", candidate_country))
                ]
                status_errors: list[str] = []
                ids = [job["external_id"] for job in batch if job["external_id"].isdigit()]
                status_map: dict[str, str] = {}
                if ids:
                    try:
                        status_payload = await _get_json(
                            client, JOBICY_STATUS_URL, {"ids": ",".join(ids[:100])},
                            cache_ttl=600,
                        )
                        status_map = _jobicy_status_map(status_payload)
                    except (httpx.HTTPError, ValueError) as exc:
                        status_errors.append(type(exc).__name__)
                for job in batch:
                    status = status_map.get(job["external_id"], "unknown")
                    job["_availability_status"] = status
                    if status == "closed":
                        job["active"] = False
                records.extend(batch)
                status_incomplete = (
                    len(status_map) < len(ids)
                    or any(status == "unknown" for status in status_map.values())
                )
                details = list(dict.fromkeys(status_errors))
                if status_incomplete:
                    details.append("Some listing availability statuses are unknown.")
                source_results.append({
                    "source": "Jobicy", "fetched": len(batch), "status_checked": len(status_map),
                    "status": "unavailable" if status_errors and not batch else (
                        "partial" if status_errors or status_incomplete else "available"
                    ),
                    "detail": "; ".join(details) or None,
                    "attribution": "Jobicy (https://jobicy.com)",
                })
            except (httpx.HTTPError, ValueError) as exc:
                source_results.append({
                    "source": "Jobicy", "fetched": 0, "status": "unavailable",
                    "detail": type(exc).__name__, "attribution": "Jobicy (https://jobicy.com)",
                })
        else:
            source_results.append({
                "source": "Jobicy", "fetched": 0, "status": "skipped",
                "detail": "Remote work is disabled in this profile.", "attribution": "Jobicy (https://jobicy.com)",
            })

    deduplicated: dict[str, dict[str, Any]] = {}
    for job in records:
        deduplicated.setdefault(job["source_url"], job)
    return {
        "roles_searched": roles,
        "country": country_code,
        "jobs": list(deduplicated.values()),
        "sources": source_results,
    }
