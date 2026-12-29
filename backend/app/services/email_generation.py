from __future__ import annotations

from typing import Any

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


def generate_personalized_email(
    profile: CandidateProfile,
    job: JobListing,
    research: CompanyResearch,
    contact: RecruiterContact | None,
) -> tuple[str, str, str | None]:
    """Create a short, source-grounded draft with no external AI/API cost."""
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
    fit_parts = [part for part in (company_context, work_text, project_text, skill_text) if part]
    relevance = " ".join(fit_parts)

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
    return subject, body, _recommend_resume(profile, job)
