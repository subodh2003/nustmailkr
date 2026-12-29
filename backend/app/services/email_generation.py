import json
from typing import Any

import httpx

from app.core.config import settings
from app.models import CandidateProfile, CompanyResearch, JobListing, RecruiterContact


async def generate_personalized_email(
    profile: CandidateProfile,
    job: JobListing,
    research: CompanyResearch,
    contact: RecruiterContact | None,
) -> tuple[str, str]:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    contact_name = contact.name if contact and contact.name else "Hiring Team"
    remote_or_relocation = (
        "The role is on-site outside Pune. State that the candidate is open to relocating."
        if not job.remote and "pune" not in job.location.lower()
        else "Do not add a relocation statement."
    )
    compensation = (
        "The job has published compensation. Do not mention salary or stipend."
        if job.compensation_disclosed or job.salary_min_monthly_inr is not None or job.stipend_monthly_inr is not None
        else "Compensation is undisclosed. State that it is open for discussion based on the role and company budget."
    )
    context: dict[str, Any] = {
        "candidate": {
            "name": profile.full_name,
            "education": profile.education,
            "location": profile.location,
            "availability": profile.availability,
            "skills": profile.skills,
            "projects": profile.projects,
            "github": profile.github_url,
            "linkedin": profile.linkedin_url,
        },
        "role": {
            "title": job.title,
            "company": job.company_name,
            "location": job.location,
            "employment_type": job.employment_type,
            "description": job.description[:12000],
        },
        "company_research": {
            "product_summary": research.product_summary,
            "technology_stack": research.technology_stack,
            "recent_initiatives": research.recent_initiatives,
            "role_relevance": research.role_relevance,
            "source_urls": research.source_urls,
        },
        "contact_name": contact_name,
        "compensation_instruction": compensation,
        "location_instruction": remote_or_relocation,
    }
    system = (
        "Write a concise, natural job-application email in the candidate's first person. "
        "Return only valid JSON with exactly two string keys: subject and body. "
        "Do not invent company facts, engineering problems, contacts, metrics, experience or skills. "
        "Use only the supplied role and company research. Mention one specific documented product, "
        "initiative or engineering requirement and connect it to one or two supplied projects. "
        "Be honest about gaps; do not claim experience not in the profile. Keep it conversational, "
        "professional and semi-technical, not generic or overly polished. Include the candidate's "
        "Pune location and immediate availability. Include the exact GitHub and LinkedIn URLs. "
        "Say the resume is attached. Follow the compensation and relocation instructions. "
        "Do not add a Candidate Details section. Aim for 120-180 words."
    )
    user = "Create the email using only this structured context:\n" + json.dumps(context, ensure_ascii=False)
    async with httpx.AsyncClient(timeout=45) as client:
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": "Bearer " + settings.openai_api_key},
            json={
                "model": settings.openai_model,
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            },
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
    parsed = json.loads(content)
    subject = str(parsed.get("subject", "")).strip()
    body = str(parsed.get("body", "")).strip()
    if not subject or not body:
        raise ValueError("The email model returned an empty subject or body.")

    additions = []
    if profile.github_url not in body:
        additions.append("GitHub: " + profile.github_url)
    if profile.linkedin_url not in body:
        additions.append("LinkedIn: " + profile.linkedin_url)
    if "resume" not in body.lower():
        additions.append("I've attached my resume for your reference.")
    if not job.remote and "pune" not in job.location.lower() and "relocat" not in body.lower():
        additions.append("I'm also open to relocating for this on-site opportunity.")
    if not (job.compensation_disclosed or job.salary_min_monthly_inr is not None or job.stipend_monthly_inr is not None):
        if "open for discussion" not in body.lower():
            additions.append("Compensation is open for discussion based on the role and company budget.")
    if additions:
        body = body.rstrip() + "\n\n" + "\n".join(additions)
    return subject[:300], body
