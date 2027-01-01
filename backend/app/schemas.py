from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class ProfileUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = Field(default=None, max_length=40)
    location: str | None = None
    availability: str | None = None
    total_experience_years: float | None = Field(default=None, ge=0, le=60)
    work_experience: list[dict[str, Any]] | None = None
    education: list[dict[str, Any]] | None = None
    skills: list[str] | None = None
    projects: list[dict[str, Any]] | None = None
    github_url: HttpUrl | None = None
    linkedin_url: HttpUrl | None = None
    preferences: dict[str, Any] | None = None

    @field_validator("github_url", "linkedin_url", mode="before")
    @classmethod
    def empty_profile_urls_are_optional(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    phone: str
    location: str
    availability: str
    total_experience_years: float | None
    work_experience: list[dict[str, Any]]
    education: list[dict[str, Any]]
    skills: list[str]
    projects: list[dict[str, Any]]
    github_url: str
    linkedin_url: str
    preferences: dict[str, Any]
    updated_at: datetime


class JobCreate(BaseModel):
    source_kind: str = "manual"
    source_board: str = ""
    source_url: str = Field(min_length=8, max_length=1000)
    external_id: str = Field(min_length=1, max_length=180)
    title: str = Field(min_length=2, max_length=300)
    company_name: str = Field(min_length=2, max_length=240)
    location: str = "Not disclosed"
    remote: bool = False
    remote_countries: list[str] = Field(default_factory=list)
    employment_type: str | None = None
    experience_text: str | None = None
    min_experience_years: float | None = Field(default=None, ge=0, le=50)
    education_text: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    salary_min_monthly_inr: int | None = Field(default=None, ge=0)
    salary_max_monthly_inr: int | None = Field(default=None, ge=0)
    stipend_monthly_inr: int | None = Field(default=None, ge=0)
    compensation_disclosed: bool = False
    bond_months: int | None = Field(default=None, ge=0)
    bond_penalty_inr: int | None = Field(default=None, ge=0)
    published_at: datetime | None = None
    description: str = ""
    active: bool = True


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_kind: str
    source_board: str
    source_url: str
    external_id: str
    title: str
    company_name: str
    location: str
    remote: bool
    remote_countries: list[str]
    employment_type: str | None
    experience_text: str | None
    min_experience_years: float | None
    education_text: str | None
    required_skills: list[str]
    salary_min_monthly_inr: int | None
    salary_max_monthly_inr: int | None
    stipend_monthly_inr: int | None
    compensation_disclosed: bool
    bond_months: int | None
    bond_penalty_inr: int | None
    published_at: datetime | None
    description: str
    active: bool
    last_verified_at: datetime | None
    created_at: datetime


class MatchRead(BaseModel):
    job_id: int
    score: int
    status: str
    breakdown: dict[str, int]
    reasons: list[str]
    missing_skills: list[str]
    evaluated_at: datetime


class ApplicationCreate(BaseModel):
    job_id: int
    status: str = "Discovered"
    notes: str = ""
    follow_up_at: datetime | None = None


class ApplicationUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None
    follow_up_at: datetime | None = None


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    status: str
    notes: str
    applied_at: datetime | None
    follow_up_at: datetime | None
    created_at: datetime
    job: JobRead


class ApplicationEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    previous_status: str | None
    new_status: str
    note: str
    created_at: datetime


class FollowUpCreate(BaseModel):
    due_at: datetime
    note: str = ""


class FollowUpRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    due_at: datetime
    note: str
    completed: bool
    created_at: datetime


class CompanyResearchCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=240)
    product_summary: str = Field(min_length=10)
    technology_stack: list[str] = Field(default_factory=list)
    recent_initiatives: list[dict[str, Any]] = Field(default_factory=list)
    role_relevance: str = ""
    source_urls: list[HttpUrl] = Field(min_length=1)


class CompanyResearchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_name: str
    product_summary: str
    technology_stack: list[str]
    recent_initiatives: list[dict[str, Any]]
    role_relevance: str
    source_urls: list[str]
    created_at: datetime


class RecruiterContactCreate(BaseModel):
    company_name: str = Field(min_length=2, max_length=240)
    name: str | None = None
    designation: str | None = None
    linkedin_url: HttpUrl | None = None
    public_email: str | None = None
    evidence_url: HttpUrl


class RecruiterContactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company_name: str
    name: str | None
    designation: str | None
    linkedin_url: str | None
    public_email: str | None
    evidence_url: str
    verified: bool
    created_at: datetime


class ContactVerification(BaseModel):
    verified: bool


class EmailDraftRequest(BaseModel):
    contact_id: int | None = None


class EmailDraftUpdate(BaseModel):
    subject: str = Field(min_length=3, max_length=300)
    body: str = Field(min_length=20)


class EmailDraftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    job_id: int
    contact_id: int | None
    recipient: str | None
    subject: str
    body: str
    status: str
    resume_attachment_required: bool
    recommended_resume: str | None = None
    resume_filename: str | None
    approved_at: datetime | None
    sent_at: datetime | None
    created_at: datetime


class IngestResult(BaseModel):
    source: str
    fetched: int
    inserted: int
    duplicates: int
    skipped: int


class JobSourceCreate(BaseModel):
    kind: Literal["greenhouse", "lever", "ashby"]
    board_key: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9_-]+$")
    company_name: str = Field(default="", max_length=240)
    enabled: bool = True


class JobSourceUpdate(BaseModel):
    enabled: bool | None = None


class JobSourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    board_key: str
    company_name: str
    enabled: bool
    last_fetched_at: datetime | None


class AccountConsent(BaseModel):
    accept_terms: bool
    accept_privacy: bool


class AccountRead(BaseModel):
    uid: str
    email: str
    email_verified: bool
    plan: str
    status: str
    terms_version: str | None
    privacy_version: str | None
    terms_accepted: bool
    privacy_accepted: bool
    required_terms_version: str
    required_privacy_version: str



class AccountUsageRead(BaseModel):
    email_sends_today: int
    active_applications: int
    active_application_limit: int
    active_applications_remaining: int
    saved_job_boards: int
    saved_job_board_limit: int
    saved_job_boards_remaining: int
    resume_storage_used_bytes: int
    resume_storage_limit_bytes: int
    resume_storage_remaining_bytes: int
    email_sends_limit: int
    email_sends_remaining: int
    email_sending_enabled: bool
    ai_drafts_today: int
    ai_drafts_limit: int
    ai_generation_enabled: bool
    template_drafts_available: bool
