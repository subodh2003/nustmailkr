from datetime import datetime, timezone
import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application, JobListing, JobMatch, JobSource
from app.schemas import (
    ApplicationCreate, ApplicationRead, ApplicationUpdate, IngestResult, JobCreate, JobRead,
    MatchRead, ProfileRead, ProfileUpdate,
)
from app.seed import ensure_default_profile
from app.services.matching import ALLOWED_STATUSES, evaluate_job
from app.services.sources import fetch_ashby, fetch_greenhouse, fetch_lever, parse_datetime

router = APIRouter(prefix="/api")


@router.get("/profile", response_model=ProfileRead)
def get_profile(db: Session = Depends(get_db)):
    return ensure_default_profile(db)


@router.put("/profile", response_model=ProfileRead)
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db)):
    profile = ensure_default_profile(db)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, key, str(value) if key in {"github_url", "linkedin_url"} and value else value)
    db.commit()
    db.refresh(profile)
    return profile


@router.get("/jobs", response_model=list[JobRead])
def list_jobs(
    active: bool | None = None,
    q: str | None = Query(default=None, max_length=160),
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
):
    query = select(JobListing).order_by(JobListing.created_at.desc()).limit(limit)
    if active is not None:
        query = query.where(JobListing.active.is_(active))
    if q:
        query = query.where(JobListing.title.ilike(f"%{q}%") | JobListing.company_name.ilike(f"%{q}%"))
    return list(db.scalars(query))


@router.post("/jobs", response_model=JobRead, status_code=201)
def create_job(payload: JobCreate, db: Session = Depends(get_db)):
    source_key = f"{payload.source_kind}:{payload.external_id}"
    job = JobListing(source_key=source_key, **payload.model_dump())
    db.add(job)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A listing with this source ID or URL already exists.") from exc
    db.refresh(job)
    return job


@router.get("/jobs/{job_id}", response_model=JobRead)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(JobListing, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.post("/jobs/{job_id}/evaluate", response_model=MatchRead)
def evaluate_one(job_id: int, db: Session = Depends(get_db)):
    job = db.get(JobListing, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    profile = ensure_default_profile(db)
    result = evaluate_job(profile, job)
    match = db.scalar(select(JobMatch).where(
        JobMatch.profile_id == profile.id, JobMatch.job_id == job.id
    ))
    if match is None:
        match = JobMatch(profile_id=profile.id, job_id=job.id, **result)
        db.add(match)
    else:
        for key, value in result.items():
            setattr(match, key, value)
        match.evaluated_at = datetime.now(timezone.utc)
    db.commit()
    return MatchRead(job_id=job.id, evaluated_at=match.evaluated_at, **result)


@router.post("/jobs/evaluate-all")
def evaluate_all(db: Session = Depends(get_db)):
    profile = ensure_default_profile(db)
    jobs = list(db.scalars(select(JobListing).where(JobListing.active.is_(True))))
    for job in jobs:
        result = evaluate_job(profile, job)
        match = db.scalar(select(JobMatch).where(
            JobMatch.profile_id == profile.id, JobMatch.job_id == job.id
        ))
        if match is None:
            db.add(JobMatch(profile_id=profile.id, job_id=job.id, **result))
        else:
            for key, value in result.items():
                setattr(match, key, value)
            match.evaluated_at = datetime.now(timezone.utc)
    db.commit()
    return {"evaluated": len(jobs)}


@router.get("/matches")
def list_matches(
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
):
    profile = ensure_default_profile(db)
    query = select(JobMatch, JobListing).join(JobListing).where(JobMatch.profile_id == profile.id)
    if status:
        query = query.where(JobMatch.status == status)
    query = query.order_by(JobMatch.score.desc()).limit(limit)
    return [
        {"job": JobRead.model_validate(job), "match": MatchRead(
            job_id=job.id, score=match.score, status=match.status, breakdown=match.breakdown,
            reasons=match.reasons, missing_skills=match.missing_skills, evaluated_at=match.evaluated_at
        )}
        for match, job in db.execute(query)
    ]


@router.post("/sources/{kind}/{board_key}/ingest", response_model=IngestResult)
async def ingest_jobs(kind: str, board_key: str, db: Session = Depends(get_db)):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", board_key):
        raise HTTPException(status_code=422, detail="Board key contains unsupported characters.")
    fetchers = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}
    fetcher = fetchers.get(kind)
    if fetcher is None:
        raise HTTPException(status_code=400, detail="Supported sources: greenhouse, lever, ashby.")
    try:
        fetched = await fetcher(board_key)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Source fetch failed: {type(exc).__name__}") from exc

    source = db.scalar(select(JobSource).where(JobSource.kind == kind, JobSource.board_key == board_key))
    if source is None:
        source = JobSource(kind=kind, board_key=board_key, company_name=board_key)
        db.add(source)
    source.last_fetched_at = datetime.now(timezone.utc)
    inserted = duplicates = skipped = 0
    for item in fetched:
        if not item.get("source_url") or not item.get("external_id"):
            skipped += 1
            continue
        source_key = f"{kind}:{item['external_id']}"
        existing = db.scalar(select(JobListing).where(
            (JobListing.source_key == source_key) | (JobListing.source_url == item["source_url"])
        ))
        if existing:
            duplicates += 1
            continue
        location = item["location"]
        remote = "remote" in location.lower()
        remote_countries = ["India"] if remote and "india" in location.lower() else []
        db.add(JobListing(
            source_key=source_key, source_kind=kind, external_id=item["external_id"],
            source_url=item["source_url"], title=item["title"], company_name=board_key,
            location=location, remote=remote, remote_countries=remote_countries,
            employment_type=item.get("employment_type"), description=item["description"],
            published_at=parse_datetime(item.get("published_at")), active=True,
            last_verified_at=datetime.now(timezone.utc),
        ))
        inserted += 1
    db.commit()
    return IngestResult(source=kind, fetched=len(fetched), inserted=inserted,
                        duplicates=duplicates, skipped=skipped)


@router.get("/applications", response_model=list[ApplicationRead])
def list_applications(db: Session = Depends(get_db)):
    return list(db.scalars(select(Application).order_by(Application.created_at.desc())))


@router.post("/applications", response_model=ApplicationRead, status_code=201)
def create_application(payload: ApplicationCreate, db: Session = Depends(get_db)):
    if payload.status not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="Unsupported application status.")
    if db.get(JobListing, payload.job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    application = Application(**payload.model_dump())
    db.add(application)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An application already exists for this job.") from exc
    db.refresh(application)
    return application


@router.patch("/applications/{application_id}", response_model=ApplicationRead)
def update_application(application_id: int, payload: ApplicationUpdate, db: Session = Depends(get_db)):
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    changes: dict[str, Any] = payload.model_dump(exclude_unset=True)
    if changes.get("status") and changes["status"] not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="Unsupported application status.")
    for key, value in changes.items():
        setattr(application, key, value)
    db.commit()
    db.refresh(application)
    return application
