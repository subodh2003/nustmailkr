from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CandidateProfile


DEFAULT_PROFILE = {
    "full_name": "",
    "email": "",
    "location": "",
    "availability": "",
    "education": [],
    "skills": [],
    "projects": [],
    "github_url": "",
    "linkedin_url": "",
    "preferences": {},
}


def ensure_default_profile(db: Session, owner_id: str = "local", email: str = "") -> CandidateProfile:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.owner_id == owner_id))
    if profile is None:
        values = {**DEFAULT_PROFILE, "owner_id": owner_id, "email": email or DEFAULT_PROFILE["email"]}
        profile = CandidateProfile(**values)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    elif email and not profile.email:
        profile.email = email
        db.commit()
        db.refresh(profile)
    return profile
