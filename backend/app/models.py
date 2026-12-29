from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(120), unique=True, default="local")
    full_name: Mapped[str] = mapped_column(String(160), default="Subodh Wagh")
    email: Mapped[str] = mapped_column(String(320), default="subodhwagh1122@gmail.com")
    location: Mapped[str] = mapped_column(String(160), default="Pune, Maharashtra, India")
    availability: Mapped[str] = mapped_column(String(80), default="Immediate joiner")
    education: Mapped[list] = mapped_column(JSON, default=list)
    skills: Mapped[list] = mapped_column(JSON, default=list)
    projects: Mapped[list] = mapped_column(JSON, default=list)
    github_url: Mapped[str] = mapped_column(String(500), default="https://github.com/subodh2003")
    linkedin_url: Mapped[str] = mapped_column(String(500), default="https://linkedin.com/in/subodh-wagh")
    preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class JobSource(Base):
    __tablename__ = "job_sources"
    __table_args__ = (UniqueConstraint("kind", "board_key", name="uq_source_kind_board"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    board_key: Mapped[str] = mapped_column(String(180))
    company_name: Mapped[str] = mapped_column(String(180))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class JobListing(Base):
    __tablename__ = "job_listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_key: Mapped[str] = mapped_column(String(420), unique=True, index=True)
    source_kind: Mapped[str] = mapped_column(String(40))
    source_url: Mapped[str] = mapped_column(String(1000), unique=True)
    external_id: Mapped[str] = mapped_column(String(180))
    title: Mapped[str] = mapped_column(String(300), index=True)
    company_name: Mapped[str] = mapped_column(String(240), index=True)
    location: Mapped[str] = mapped_column(String(300), default="Not disclosed")
    remote: Mapped[bool] = mapped_column(Boolean, default=False)
    remote_countries: Mapped[list] = mapped_column(JSON, default=list)
    employment_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    experience_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    min_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    education_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    required_skills: Mapped[list] = mapped_column(JSON, default=list)
    salary_min_monthly_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max_monthly_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stipend_monthly_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compensation_disclosed: Mapped[bool] = mapped_column(Boolean, default=False)
    bond_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bond_penalty_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class JobMatch(Base):
    __tablename__ = "job_matches"
    __table_args__ = (UniqueConstraint("profile_id", "job_id", name="uq_profile_job_match"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("candidate_profiles.id", ondelete="CASCADE"))
    job_id: Mapped[int] = mapped_column(ForeignKey("job_listings.id", ondelete="CASCADE"))
    score: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32))
    breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    missing_skills: Mapped[list] = mapped_column(JSON, default=list)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("job_listings.id", ondelete="RESTRICT"), unique=True)
    status: Mapped[str] = mapped_column(String(40), default="Discovered")
    notes: Mapped[str] = mapped_column(Text, default="")
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    job: Mapped[JobListing] = relationship()


class RecruiterContact(Base):
    __tablename__ = "recruiter_contacts"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_name: Mapped[str] = mapped_column(String(240), index=True)
    name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(180), nullable=True)
    linkedin_url: Mapped[str | None] = mapped_column(String(700), nullable=True)
    public_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    evidence_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)


class EmailDraft(Base):
    __tablename__ = "email_drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("job_listings.id", ondelete="CASCADE"))
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("recruiter_contacts.id", ondelete="SET NULL"), nullable=True)
    recipient: Mapped[str | None] = mapped_column(String(320), nullable=True)
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="Draft")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
