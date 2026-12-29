from app.models import CandidateProfile, CompanyResearch, JobListing, RecruiterContact


def generate_personalized_email(
    profile: CandidateProfile,
    job: JobListing,
    research: CompanyResearch,
    contact: RecruiterContact | None,
) -> tuple[str, str]:
    """Generate a predictable draft without an external AI API or usage charges."""
    name = profile.full_name.strip() or "I"
    greeting = contact.name.strip() if contact and contact.name else "Hiring Team"
    subject = f"Application for {job.title} at {job.company_name}"[:300]
    parts = [
        f"Hello {greeting},", "",
        f"I am reaching out regarding the {job.title} opportunity at {job.company_name}.",
    ]
    if research.product_summary.strip():
        parts.extend(["", f"I am interested in the work your team is doing: {research.product_summary.strip()[:500]}"])
    if research.role_relevance.strip():
        parts.extend(["", research.role_relevance.strip()[:400]])
    projects = [p for p in profile.projects if isinstance(p, dict) and p.get("name")]
    if projects:
        names = ", ".join(str(p["name"]) for p in projects[:2])
        parts.extend(["", f"My relevant project work includes {names}."])
    skills = [str(skill).strip() for skill in profile.skills[:8] if str(skill).strip()]
    if skills:
        parts.extend(["", "My skills include " + ", ".join(skills) + "."])
    if profile.location.strip():
        parts.extend(["", f"I am currently based in {profile.location.strip()}."])
    if profile.availability.strip():
        parts.append(f"My availability is {profile.availability.strip()}.")
    if profile.github_url.strip():
        parts.append("GitHub: " + profile.github_url.strip())
    if profile.linkedin_url.strip():
        parts.append("LinkedIn: " + profile.linkedin_url.strip())
    parts.extend(["", "I have attached my resume for your consideration.", "", "Regards,", name])
    return subject, "\n".join(parts)
