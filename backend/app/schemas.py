from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ProfileUpdate(BaseModel):
    full_name: str | None = None
    email: str | None = None
    location: str | None = None
    availability: str | None = None
    education: list[dict[str, Any]] | None = None
    skills: list[str] | None = None
    projects: list[dict[str, Any]] | None = None
    github_url: HttpUrl | None = None
    linkedin_url: HttpUrl | None = None
    preferences: dict[str, Any] | None = None


class ProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    location: str
    availability: str
    education: list[dict[str, Any]]
    skills: list[str]
    projects: list[dict[str, Any]]
    github_url: str
    linkedin_url: str
    preferences: dict[str, Any]
    updated_at: datetime


class JobCreate(BaseModel):
    source_kind: str = "manual"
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


class IngestResult(BaseModel):
    source: str
    fetched: int
    inserted: int
    duplicates: int
    skipped: int
