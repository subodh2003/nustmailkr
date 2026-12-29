from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CandidateProfile


DEFAULT_PROFILE = {
    "owner_id": "local",
    "full_name": "Subodh Wagh",
    "email": "subodhwagh1122@gmail.com",
    "location": "Pune, Maharashtra, India",
    "availability": "Immediate joiner",
    "education": [
        {"degree": "M.Sc. Computer Science", "institution": "Savitribai Phule Pune University", "year": 2026, "cgpa": 7.93},
        {"degree": "B.Sc. Computer Science", "institution": "PVP College, Pravaranagar", "year": 2024, "cgpa": 8.60},
    ],
    "skills": ["Python", "C", "Go", "Java", "Bash", "FastAPI", "REST APIs", "PostgreSQL", "SQL",
               "Linux", "TCP sockets", "concurrency", "synchronization", "memory management",
               "IPC", "Git", "Docker", "Docker Compose", "pytest"],
    "projects": [
        {"name": "Concurrent In-Memory KV Cache Server", "stack": ["Go", "TCP sockets", "concurrency", "sharding", "synchronization"]},
        {"name": "Transactional Event Processor", "stack": ["Python", "FastAPI", "PostgreSQL", "idempotency", "transactions"]},
        {"name": "EVPN-VXLAN Data Center Fabric Emulator", "stack": ["Python", "Linux networking", "FRRouting", "BGP", "VXLAN"]},
        {"name": "Recursive-Descent Language Translator", "stack": ["C", "parsing", "low-level code generation"]},
    ],
    "github_url": "https://github.com/subodh2003",
    "linkedin_url": "https://linkedin.com/in/subodh-wagh",
    "preferences": {
        "preferred_roles": ["Software Development Engineer", "Backend Developer", "Software Engineer",
                           "Python Developer", "Systems Software Engineer", "C/C++ Developer",
                           "Infrastructure Software Engineer", "Networking Software Engineer"],
        "preferred_locations": ["Pune", "Mumbai", "Bengaluru", "Vijayawada", "Hyderabad", "Remote India"],
        "minimum_monthly_inr": {"Pune": 15000, "other": 30000},
        "excluded_companies": ["Moonfire", "Tridiagonal Software", "MHTECHIN", "ReliaQuest",
                               "Zunderdog", "Sadhana IT Solutions", "Xtrazon", "FactWise"],
        "max_bond_months": 12,
        "max_bond_penalty_inr": 100000,
        "exclude_roles": ["FDE", "DevOps", "QA", "Customer Support"],
        "remote_country": "India",
    },
}


def ensure_default_profile(db: Session) -> CandidateProfile:
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.owner_id == "local"))
    if profile is None:
        profile = CandidateProfile(**DEFAULT_PROFILE)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile
