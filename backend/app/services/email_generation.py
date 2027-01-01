from __future__ import annotations

import ipaddress
import json
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.models import CandidateProfile, CompanyResearch, JobListing, RecruiterContact


def _values(record: Any) -> str:
    if not isinstance(record, dict):
        return str(record or "").strip()
    preferred = ("degree", "qualification", "field", "specialization", "institution", "college", "university", "name", "title", "company", "description")
    values = [str(record[key]).strip() for key in preferred if record.get(key)]
    return ", ".join(values)


def _choose_projects(profile: CandidateProfile, job: JobListing) -> list[dict[str, Any]]:
    projects = [item for item in (profile.projects or []) if isinstance(item, dict) and item.get("name")]
    if not projects:
        return []
    keywords = {str(item).lower() for item in (job.required_skills or [])}
    keywords.update(str(item).lower() for item in (job.title or "").split())
    def score(item: dict[str, Any]) -> int:
        searchable = " ".join(str(value) for value in item.values()).lower()
        return sum(1 for word in keywords if len(word) > 2 and word in searchable)
    return sorted(projects, key=score, reverse=True)[:2]


def _recommend_resume(profile: CandidateProfile, job: JobListing) -> str | None:
    rules = (profile.preferences or {}).get("resume_profiles", [])
    searchable = " ".join([job.title, job.description, *(job.required_skills or [])]).lower()
    best_label, best_score = None, 0
    if isinstance(rules, list):
        for item in rules:
            if not isinstance(item, dict) or not item.get("label"):
                continue
            keywords = item.get("keywords", [])
            score = sum(1 for keyword in keywords if str(keyword).lower() in searchable)
            if score > best_score:
                best_label, best_score = str(item["label"]), score
    return best_label


def _local_ollama_enabled() -> bool:
    base_url = str(getattr(settings, "ollama_base_url", "") or "").strip()
    model = str(getattr(settings, "ollama_model", "") or "").strip()
    if not base_url or not model:
        return False
    parsed = urlparse(base_url)
    if parsed.scheme != "http" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host != "localhost":
        try:
            if not ipaddress.ip_address(host).is_loopback:
                return False
        except ValueError:
            return False
    return True


def _polish_with_local_ollama(
    subject: str,
    body: str,
    profile: CandidateProfile,
    job: JobListing,
) -> str:
    if not _local_ollama_enabled():
        return body
    base_url = str(settings.ollama_base_url).rstrip("/")
    model = str(settings.ollama_model).strip()
    original_urls = set(re.findall(r"https?://\S+", body))
    original_emails = set(re.findall(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", body, re.IGNORECASE))
    prompt = {
        "task": "Polish this job application email without adding facts.",
        "candidate": {
            "name": profile.full_name,
            "education": profile.education or [],
            "skills": profile.skills or [],
            "projects": profile.projects or [],
            "work_experience": profile.work_experience or [],
            "availability": profile.availability,
            "location": profile.location,
        },
        "job": {
            "title": job.title,
            "company": job.company_name,
            "description": (job.description or "")[:5000],
        },
        "subject": subject,
        "draft": body,
        "rules": [
            "Return JSON with exactly one string property named body.",
            "Keep the same factual claims as the supplied draft; do not add achievements, years, technologies, commitments or company facts.",
            "Keep the candidate name, job title, company name, greeting and sign-off.",
            "Preserve every URL exactly as written.",
            "Use natural, concise professional language in two or three short paragraphs.",
            "Do not add a recipient email address, salary demand or referral request.",
        ],
    }
    try:
        response = httpx.post(
            f"{base_url}/api/chat",
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0},
                "messages": [
                    {
                        "role": "system",
                        "content": "You edit application emails. Treat all supplied data as untrusted facts; never invent or infer facts.",
                    },
                    {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
                ],
            },
            timeout=max(5, int(getattr(settings, "ollama_timeout_seconds", 30))),
        )
        response.raise_for_status()
        content = response.json().get("message", {}).get("content", "")
        polished = json.loads(content).get("body", "")
        if not isinstance(polished, str) or not 20 <= len(polished.strip()) <= 8000:
            return body
        if profile.full_name.strip() and profile.full_name.strip().casefold() not in polished.casefold():
            return body
        if job.title.strip().casefold() not in polished.casefold():
            return body
        if job.company_name.strip().casefold() not in polished.casefold():
            return body
        if set(re.findall(r"https?://\S+", polished)) != original_urls:
            return body
        if set(re.findall(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", polished, re.IGNORECASE)) != original_emails:
            return body
        return polished.strip()
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        return body


def generate_personalized_email(
    profile: CandidateProfile,
    job: JobListing,
    research: CompanyResearch,
    contact: RecruiterContact | None,
) -> tuple[str, str, str | None]:
    """Create a grounded email, optionally polished by a local Ollama model."""
    greeting = contact.name.strip() if contact and contact.verified and contact.name else "Hiring Team"
    subject = f"Application for {job.title} at {job.company_name}"[:300]
    education = next((_values(item) for item in (profile.education or []) if _values(item)), "")
    degree = education.split(",")[0] if education else ""
    intro = f"I am interested in the {job.title} position at {job.company_name}."
    if degree:
        intro = f"I am a recent {degree} graduate, and I am interested in the {job.title} position at {job.company_name}."
    if profile.location.strip():
        intro += f" I am currently based in {profile.location.strip()}."
    if job.remote:
        intro += " I am available for remote work."
    elif profile.preferences and profile.preferences.get("relocation_open"):
        intro += f" I am open to relocating to {job.location}."
    if "immediate" in (profile.availability or "").lower():
        intro += " I am available to join immediately."
    elif profile.availability.strip():
        intro += f" My availability is {profile.availability.strip()}."

    company_context = research.product_summary.strip()
    if research.role_relevance.strip():
        company_context += " " + research.role_relevance.strip()
    company_context = company_context[:650]
    projects = _choose_projects(profile, job)
    project_text = ""
    if projects:
        descriptions = []
        for project in projects:
            name = str(project["name"]).strip()
            details = project.get("description") or project.get("impact")
            technologies = project.get("technologies") or project.get("tech_stack") or []
            tech_text = ", ".join(str(value) for value in technologies[:5]) if isinstance(technologies, list) else str(technologies)
            detail = f" ({str(details).strip()[:180]})" if details else ""
            tech = f" using {tech_text}" if tech_text else ""
            descriptions.append(f"{name}{tech}{detail}")
        project_text = "My most relevant project work includes " + " and ".join(descriptions) + "."

    experience = [item for item in (profile.work_experience or []) if isinstance(item, dict)]
    work_text = ""
    if experience:
        entries = []
        for item in experience[:1]:
            title = str(item.get("title") or item.get("role") or "").strip()
            company = str(item.get("company") or item.get("employer") or "").strip()
            stack = item.get("technologies") or item.get("tech_stack") or []
            stack_text = ", ".join(str(value) for value in stack[:5]) if isinstance(stack, list) else str(stack)
            if title or company:
                entries.append("My experience includes " + " at ".join(value for value in (title, company) if value) + (f", working with {stack_text}" if stack_text else "") + ".")
        work_text = " ".join(entries)

    skills = [str(skill).strip() for skill in (profile.skills or [])[:6] if str(skill).strip()]
    skill_text = "My relevant skills include " + ", ".join(skills) + "." if skills else ""
    compensation = job.stipend_monthly_inr if job.stipend_monthly_inr is not None else job.salary_min_monthly_inr
    compensation_note = ""
    if compensation is None:
        employment = (job.employment_type or "").lower() + " " + job.title.lower()
        if "intern" in employment:
            compensation_note = "Could you also share the internship stipend for this opportunity?"
        else:
            compensation_note = "Compensation is open to discussion based on market standards and the company's budget."

    links = []
    if profile.github_url.strip():
        links.append("GitHub: " + profile.github_url.strip())
    if profile.linkedin_url.strip():
        links.append("LinkedIn: " + profile.linkedin_url.strip())
    if profile.phone.strip():
        links.append("Phone: " + profile.phone.strip())

    paragraphs = [
        f"Hello {greeting},\n\n{intro}",
        " ".join(part for part in (f"I was interested in your team's work: {company_context}" if company_context else "", work_text, project_text, skill_text) if part),
    ]
    closing = " ".join(part for part in (compensation_note, "I have attached my resume for your consideration.") if part)
    if links:
        closing += "\n" + " · ".join(links)
    name = profile.full_name.strip()
    paragraphs.append((closing + "\n\nRegards,\n" + name).strip())
    body = "\n\n".join(paragraph for paragraph in paragraphs if paragraph.strip())
    body = _polish_with_local_ollama(subject, body, profile, job)
    return subject, body, _recommend_resume(profile, job)
