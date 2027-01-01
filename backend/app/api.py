from datetime import datetime, timezone
import base64
import re
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import current_user_auth_time, current_user_email, current_user_id, delete_firebase_user
from app.db import get_db
from app.models import (
    Application, ApplicationEvent, CandidateProfile, CompanyResearch, EmailDraft, EmailHistory,
    FollowUp, IntegrationAccount, JobListing, JobMatch, JobSource, OAuthState, RecruiterContact, UserAccount,
)
from app.schemas import (
    AccountConsent, AccountRead, AccountUsageRead, ApplicationCreate, ApplicationEventRead, ApplicationRead, ApplicationUpdate,
    CompanyResearchCreate, CompanyResearchRead, ContactVerification, EmailDraftRead,
    EmailDraftRequest, EmailDraftUpdate, FollowUpCreate, FollowUpRead, IngestResult,
    JobCreate, JobRead, JobSourceCreate, JobSourceRead, JobSourceUpdate, MatchRead, ProfileRead, ProfileUpdate, RecruiterContactCreate,
    RecruiterContactRead,
)
from app.seed import ensure_default_profile
from app.core.config import settings
from app.services.email_generation import generate_personalized_email
from app.services.discovery import discover_public_jobs
from app.services.matching import ALLOWED_STATUSES, evaluate_job
from app.services.sources import fetch_ashby, fetch_greenhouse, fetch_lever, parse_datetime

router = APIRouter(prefix="/api")


@router.get("/account/me", response_model=AccountRead)
def get_account(db: Session = Depends(get_db)):
    uid = current_user_id()
    email = current_user_email()
    if not email:
        raise HTTPException(status_code=403, detail="A verified email address is required.")
    account = db.get(UserAccount, uid)
    if account is None:
        account = UserAccount(uid=uid, email=email, email_verified=True, plan="free", status="active")
        db.add(account)
        db.commit()
        db.refresh(account)
    elif account.email != email or not account.email_verified:
        account.email = email
        account.email_verified = True
        db.commit()
        db.refresh(account)
    ensure_default_profile(db, uid, email)
    return AccountRead(
        uid=account.uid, email=account.email, email_verified=account.email_verified,
        plan=account.plan, status=account.status,
        terms_version=account.terms_version, privacy_version=account.privacy_version,
        terms_accepted=account.terms_version == settings.terms_version and settings.terms_version != "draft",
        privacy_accepted=account.privacy_version == settings.privacy_version and settings.privacy_version != "draft",
        required_terms_version=settings.terms_version, required_privacy_version=settings.privacy_version,
    )


@router.post("/account/consent", response_model=AccountRead)
def accept_account_consent(payload: AccountConsent, db: Session = Depends(get_db)):
    if not payload.accept_terms or not payload.accept_privacy:
        raise HTTPException(status_code=422, detail="Both Terms of Service and Privacy Policy must be accepted.")
    if settings.terms_version == "draft" or settings.privacy_version == "draft":
        raise HTTPException(status_code=503, detail="Legal documents are not ready for acceptance yet.")
    account = db.get(UserAccount, current_user_id())
    if account is None:
        raise HTTPException(status_code=404, detail="Account setup must be completed first.")
    now = datetime.now(timezone.utc)
    account.terms_version = settings.terms_version
    account.terms_accepted_at = now
    account.privacy_version = settings.privacy_version
    account.privacy_accepted_at = now
    db.commit()
    db.refresh(account)
    return AccountRead(
        uid=account.uid, email=account.email, email_verified=account.email_verified,
        plan=account.plan, status=account.status,
        terms_version=account.terms_version, privacy_version=account.privacy_version,
        terms_accepted=True, privacy_accepted=True,
        required_terms_version=settings.terms_version, required_privacy_version=settings.privacy_version,
    )



def _record_dict(record, excluded: set[str] | None = None) -> dict[str, Any]:
    excluded = excluded or set()
    return {
        column.name: getattr(record, column.name)
        for column in record.__table__.columns
        if column.name not in excluded
    }


@router.get("/account/usage", response_model=AccountUsageRead)
def account_usage(db: Session = Depends(get_db)):
    owner_id = current_user_id()
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    sent_today = db.scalar(
        select(func.count(EmailHistory.id))
        .join(EmailDraft, EmailDraft.id == EmailHistory.email_draft_id)
        .where(
            EmailDraft.owner_id == owner_id,
            EmailHistory.event_type.in_(["Sent", "Sending"]),
            EmailHistory.event_at >= today,
        )
    ) or 0
    email_limit = max(0, settings.free_daily_email_limit)
    application_limit = max(0, settings.free_active_application_limit)
    saved_job_boards = db.scalar(
        select(func.count(JobSource.id)).where(JobSource.owner_id == owner_id)
    ) or 0
    saved_job_board_limit = max(0, settings.free_saved_board_limit)
    active_applications = db.scalar(select(func.count(Application.id)).where(
        Application.owner_id == owner_id, Application.status.notin_(["Rejected", "Closed"])
    )) or 0
    resume_storage_limit = max(0, settings.free_account_resume_storage_limit_bytes)
    resume_storage_used = db.scalar(select(func.coalesce(func.sum(func.length(EmailDraft.resume_data)), 0)).where(
        EmailDraft.owner_id == owner_id, EmailDraft.resume_data.is_not(None)
    )) or 0
    ai_limit = max(0, settings.free_ai_daily_limit)
    return AccountUsageRead(
        active_applications=active_applications,
        active_application_limit=application_limit,
        saved_job_boards=saved_job_boards,
        saved_job_board_limit=saved_job_board_limit,
        saved_job_boards_remaining=max(0, saved_job_board_limit - saved_job_boards),
        active_applications_remaining=max(0, application_limit - active_applications),
        resume_storage_used_bytes=int(resume_storage_used),
        resume_storage_limit_bytes=resume_storage_limit,
        resume_storage_remaining_bytes=max(0, resume_storage_limit - int(resume_storage_used)),
        email_sends_today=sent_today,
        email_sends_limit=email_limit,
        email_sends_remaining=max(0, email_limit - sent_today),
        email_sending_enabled=email_limit > 0 and sent_today < email_limit,
        ai_drafts_today=0,
        ai_drafts_limit=ai_limit,
        ai_generation_enabled=False,
        template_drafts_available=True,
    )


@router.get("/account/export")
def export_account_data(db: Session = Depends(get_db)):
    owner_id = current_user_id()
    account = db.get(UserAccount, owner_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found.")
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.owner_id == owner_id))
    applications = list(db.scalars(
        select(Application).where(Application.owner_id == owner_id).order_by(Application.created_at.asc())
    ))
    application_ids = [item.id for item in applications]
    drafts = list(db.scalars(
        select(EmailDraft).where(EmailDraft.owner_id == owner_id).order_by(EmailDraft.created_at.asc())
    ))
    draft_ids = [item.id for item in drafts]
    history = list(db.scalars(
        select(EmailHistory).where(EmailHistory.email_draft_id.in_(draft_ids))
    )) if draft_ids else []
    events = list(db.scalars(
        select(ApplicationEvent).where(ApplicationEvent.application_id.in_(application_ids))
    )) if application_ids else []
    followups = list(db.scalars(
        select(FollowUp).where(FollowUp.application_id.in_(application_ids))
    )) if application_ids else []
    profile_id = profile.id if profile else None
    matches = list(db.scalars(
        select(JobMatch).where(JobMatch.profile_id == profile_id)
    )) if profile_id else []
    payload = {
        "exported_at": datetime.now(timezone.utc),
        "account": _record_dict(account),
        "profile": _record_dict(profile) if profile else None,
        "saved_job_boards": [
            _record_dict(item) for item in db.scalars(
                select(JobSource).where(JobSource.owner_id == owner_id)
            )
        ],
        "job_matches": [_record_dict(item) for item in matches],
        "applications": [
            {
                "application": _record_dict(item),
                "job": _record_dict(item.job),
                "events": [_record_dict(event) for event in events if event.application_id == item.id],
                "follow_ups": [_record_dict(item2) for item2 in followups if item2.application_id == item.id],
            } for item in applications
        ],
        "company_research": [
            _record_dict(item) for item in db.scalars(
                select(CompanyResearch).where(CompanyResearch.owner_id == owner_id)
            )
        ],
        "recruiter_contacts": [
            _record_dict(item) for item in db.scalars(
                select(RecruiterContact).where(RecruiterContact.owner_id == owner_id)
            )
        ],
        "email_drafts": [
            {
                **_record_dict(item, {"resume_data"}),
                "resume_pdf_base64": base64.b64encode(item.resume_data).decode("ascii") if item.resume_data else None,
                "history": [_record_dict(event) for event in history if event.email_draft_id == item.id],
            } for item in drafts
        ],
        "gmail_connections": [
            _record_dict(item, {"encrypted_access_token", "encrypted_refresh_token"})
            for item in db.scalars(
                select(IntegrationAccount).where(IntegrationAccount.owner_id == owner_id)
            )
        ],
        "notes": "Gmail access and refresh tokens are deliberately excluded. Resume PDFs are included as base64 in their associated email draft records.",
    }
    return JSONResponse(
        content=jsonable_encoder(payload),
        headers={"Content-Disposition": 'attachment; filename="nustmail-account-export.json"'},
    )


@router.delete("/account/me", status_code=204)
async def delete_account(db: Session = Depends(get_db)):
    owner_id = current_user_id()
    auth_time = current_user_auth_time()
    now = int(datetime.now(timezone.utc).timestamp())
    if auth_time is None or auth_time > now or now - auth_time > 300:
        raise HTTPException(status_code=401, detail="Sign in again before deleting your account.")
    account = db.get(UserAccount, owner_id)
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found.")

    gmail_accounts = list(db.scalars(
        select(IntegrationAccount).where(IntegrationAccount.owner_id == owner_id)
    ))
    if gmail_accounts:
        from app.gmail_api import _decrypt

        async with httpx.AsyncClient(timeout=15) as client:
            for gmail_account in gmail_accounts:
                encrypted_token = gmail_account.encrypted_refresh_token or gmail_account.encrypted_access_token
                token = _decrypt(encrypted_token)
                try:
                    revoked = await client.post(
                        "https://oauth2.googleapis.com/revoke", data={"token": token}
                    )
                except httpx.RequestError as exc:
                    raise HTTPException(
                        status_code=502,
                        detail="Could not confirm Gmail access revocation. Your NustMail account was not deleted; retry when Google is reachable.",
                    ) from exc
                if not revoked.is_success and revoked.status_code != 400:
                    raise HTTPException(
                        status_code=502,
                        detail="Google did not confirm Gmail access revocation. Your NustMail account was not deleted.",
                    )

    account.status = "deleting"
    db.commit()
    try:
        delete_firebase_user(owner_id)
    except Exception as exc:
        account.status = "active"
        db.commit()
        raise HTTPException(status_code=502, detail="Could not delete the authentication account. No workspace records were removed.") from exc

    application_ids = select(Application.id).where(Application.owner_id == owner_id)
    draft_ids = select(EmailDraft.id).where(EmailDraft.owner_id == owner_id)
    profile_ids = select(CandidateProfile.id).where(CandidateProfile.owner_id == owner_id)
    db.execute(delete(EmailHistory).where(EmailHistory.email_draft_id.in_(draft_ids)))
    db.execute(delete(ApplicationEvent).where(ApplicationEvent.application_id.in_(application_ids)))
    db.execute(delete(FollowUp).where(FollowUp.application_id.in_(application_ids)))
    db.execute(delete(JobMatch).where(JobMatch.profile_id.in_(profile_ids)))
    db.execute(delete(EmailDraft).where(EmailDraft.owner_id == owner_id))
    db.execute(delete(Application).where(Application.owner_id == owner_id))
    db.execute(delete(CompanyResearch).where(CompanyResearch.owner_id == owner_id))
    db.execute(delete(RecruiterContact).where(RecruiterContact.owner_id == owner_id))
    db.execute(delete(JobSource).where(JobSource.owner_id == owner_id))
    db.execute(delete(IntegrationAccount).where(IntegrationAccount.owner_id == owner_id))
    db.execute(delete(OAuthState).where(OAuthState.owner_id == owner_id))
    db.execute(delete(CandidateProfile).where(CandidateProfile.owner_id == owner_id))
    db.execute(delete(UserAccount).where(UserAccount.uid == owner_id))
    db.commit()
    return Response(status_code=204)

@router.get("/profile", response_model=ProfileRead)
def get_profile(db: Session = Depends(get_db)):
    return ensure_default_profile(db, current_user_id())


@router.put("/profile", response_model=ProfileRead)
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db)):
    profile = ensure_default_profile(db, current_user_id())
    changes = payload.model_dump(exclude_unset=True)
    preferences = changes.get("preferences")
    if preferences is not None:
        mode = preferences.get("search_mode", "assisted") if isinstance(preferences, dict) else None
        if mode not in {"assisted", "automatic"}:
            raise HTTPException(status_code=422, detail="search_mode must be assisted or automatic.")
    for key, value in changes.items():
        if key in {"github_url", "linkedin_url"}:
            value = str(value) if value else ""
        setattr(profile, key, value)
    # The verified Firebase email is authoritative; it cannot be changed in profile settings.
    verified_email = current_user_email()
    if verified_email:
        profile.email = verified_email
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
    if settings.app_env == "production":
        raise HTTPException(
            status_code=403,
            detail="Job listings are imported from supported public job boards.",
        )
    source_key = f"{payload.source_kind}:{payload.source_board}:{payload.external_id}"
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
    profile = ensure_default_profile(db, current_user_id())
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
    if profile.preferences.get("search_mode", "assisted") == "automatic":
        _auto_shortlist_job(db, profile, job, result)
    db.commit()
    return MatchRead(job_id=job.id, evaluated_at=match.evaluated_at, **result)


def _auto_shortlist_job(db: Session, profile: CandidateProfile, job: JobListing, result: dict[str, Any]) -> bool:
    """Queue a verified eligible job; never creates or sends an email."""
    prefs = profile.preferences if isinstance(profile.preferences, dict) else {}
    if prefs.get("search_mode", "assisted") != "automatic" or result.get("status") != "eligible":
        return False
    verified_at = job.last_verified_at
    if verified_at is None:
        return False
    verified_at = verified_at if verified_at.tzinfo else verified_at.replace(tzinfo=timezone.utc)
    max_hours = max(1, int(prefs.get("source_verification_max_hours", 72)))
    if (datetime.now(timezone.utc) - verified_at.astimezone(timezone.utc)).total_seconds() > max_hours * 3600:
        return False
    existing = db.scalar(select(Application.id).where(
        Application.owner_id == profile.owner_id, Application.job_id == job.id
    ))
    if existing is not None:
        return False
    active_limit = max(0, settings.free_active_application_limit)
    active_count = db.scalar(select(func.count(Application.id)).where(
        Application.owner_id == profile.owner_id, Application.status.notin_(["Rejected", "Closed"])
    )) or 0
    if active_limit == 0 or active_count >= active_limit:
        return False
    application = Application(owner_id=profile.owner_id, job_id=job.id, status="Shortlisted")
    db.add(application)
    db.flush()
    db.add(ApplicationEvent(
        application_id=application.id,
        previous_status=None,
        new_status="Shortlisted",
        note="Automatically shortlisted because the listing passed the candidate's filters and was recently verified. No email was created or sent.",
    ))
    return True


@router.post("/jobs/evaluate-all")
def evaluate_all(db: Session = Depends(get_db)):
    owner_id = current_user_id()
    profiles = list(db.scalars(select(CandidateProfile))) if owner_id == "system" else [ensure_default_profile(db, owner_id)]
    jobs = list(db.scalars(select(JobListing).where(JobListing.active.is_(True))))
    evaluated = 0
    created_shortlists = 0
    for profile in profiles:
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
            if profile.preferences.get("search_mode", "assisted") == "automatic":
                created_shortlists += int(_auto_shortlist_job(db, profile, job, result))
            evaluated += 1
    db.commit()
    return {"evaluated": evaluated, "created_shortlists": created_shortlists}


@router.post("/discovery/search")
async def discover_jobs(db: Session = Depends(get_db)):
    """Find public openings using free, no-key sources and evaluate the current user's rules."""
    profile = ensure_default_profile(db, current_user_id())
    result = await discover_public_jobs(profile)
    now = datetime.now(timezone.utc)
    inserted = duplicates = evaluated = created_shortlists = 0
    counts = {"eligible": 0, "unclear": 0, "rejected": 0}

    for raw_item in result["jobs"]:
        item = dict(raw_item)
        availability_status = item.pop("_availability_status", None)
        source_verified = (
            item["source_kind"] != "jobicy" or availability_status in {"active", "closed"}
        )
        source_key = f"{item['source_kind']}:{item['external_id']}"
        job = db.scalar(select(JobListing).where(
            (JobListing.source_key == source_key) | (JobListing.source_url == item["source_url"])
        ))
        if job is None:
            job = JobListing(
                source_key=source_key,
                last_verified_at=now if source_verified else None,
                **item,
            )
            db.add(job)
            db.flush()
            inserted += 1
        else:
            duplicates += 1
            if job.source_kind == item["source_kind"]:
                for key, value in item.items():
                    if key == "active" and item["source_kind"] == "jobicy" and availability_status == "unknown":
                        continue
                    if key in {"required_skills", "remote_countries"} and not value and getattr(job, key):
                        continue
                    if key in {"salary_min_monthly_inr", "stipend_monthly_inr", "published_at",
                               "min_experience_years", "bond_months", "bond_penalty_inr"} and value is None:
                        continue
                    setattr(job, key, value)
                if not (item["source_kind"] == "jobicy" and availability_status == "unknown"):
                    job.active = bool(item.get("active", True))
                job.last_verified_at = now if source_verified else None

        match_result = evaluate_job(profile, job)
        match = db.scalar(select(JobMatch).where(
            JobMatch.profile_id == profile.id, JobMatch.job_id == job.id
        ))
        if match is None:
            match = JobMatch(profile_id=profile.id, job_id=job.id, **match_result)
            db.add(match)
        else:
            for key, value in match_result.items():
                setattr(match, key, value)
            match.evaluated_at = now
        if match_result["status"] in counts:
            counts[match_result["status"]] += 1
        preferences = profile.preferences if isinstance(profile.preferences, dict) else {}
        if preferences.get("search_mode", "assisted") == "automatic":
            created_shortlists += int(_auto_shortlist_job(db, profile, job, match_result))
        evaluated += 1

    db.commit()
    return {
        "roles_searched": result["roles_searched"],
        "country": result["country"],
        "sources": result["sources"],
        "fetched": len(result["jobs"]),
        "inserted": inserted,
        "duplicates": duplicates,
        "evaluated": evaluated,
        **counts,
        "created_shortlists": created_shortlists,
    }


@router.get("/matches")
def list_matches(
    status: str | None = None,
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
):
    profile = ensure_default_profile(db, current_user_id())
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


SUPPORTED_FETCHERS = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
}


def _validate_board(kind: str, board_key: str) -> None:
    if kind not in SUPPORTED_FETCHERS:
        raise HTTPException(status_code=400, detail="Supported sources: greenhouse, lever, ashby.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", board_key):
        raise HTTPException(status_code=422, detail="Board key contains unsupported characters.")


def _check_saved_board_capacity(db: Session, owner_id: str, kind: str, board_key: str) -> None:
    # Serialize quota checks for authenticated accounts to prevent concurrent
    # requests from saving more boards than the account's allowance.
    db.scalar(select(UserAccount.uid).where(UserAccount.uid == owner_id).with_for_update())
    existing = db.scalar(select(JobSource.id).where(
        JobSource.owner_id == owner_id,
        JobSource.kind == kind,
        JobSource.board_key == board_key,
    ))
    if existing is not None:
        return
    limit = max(0, settings.free_saved_board_limit)
    count = db.scalar(select(func.count(JobSource.id)).where(JobSource.owner_id == owner_id)) or 0
    if limit == 0 or count >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Your free saved-board limit ({limit} per account) has been reached. Remove a board before adding another.",
        )


async def _ingest_board(
    kind: str, board_key: str, company_label: str, db: Session, owner_id: str
) -> IngestResult:
    _validate_board(kind, board_key)
    _check_saved_board_capacity(db, owner_id, kind, board_key)
    try:
        fetched = await SUPPORTED_FETCHERS[kind](board_key)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Source fetch failed: {type(exc).__name__}") from exc

    source = db.scalar(select(JobSource).where(JobSource.owner_id == owner_id, JobSource.kind == kind, JobSource.board_key == board_key))
    if source is None:
        source = JobSource(owner_id=owner_id, kind=kind, board_key=board_key, company_name=company_label)
        db.add(source)
    else:
        source.company_name = company_label

    now = datetime.now(timezone.utc)
    source.last_fetched_at = now
    inserted = duplicates = skipped = 0
    fetched_ids = {
        str(item.get("external_id", ""))
        for item in fetched
        if item.get("external_id") and item.get("source_url")
    }
    for item in fetched:
        if not item.get("source_url") or not item.get("external_id"):
            skipped += 1
            continue
        source_key = f"{kind}:{board_key}:{item['external_id']}"
        existing = db.scalar(select(JobListing).where(
            (JobListing.source_key == source_key) | (JobListing.source_url == item["source_url"])
        ))
        if existing:
            existing.last_verified_at = now
            existing.active = True
            existing.title = item["title"]
            existing.company_name = company_label
            existing.location = item["location"]
            existing.remote = "remote" in item["location"].lower()
            existing.remote_countries = (
                ["India"] if existing.remote and "india" in item["location"].lower() else []
            )
            existing.description = item["description"]
            existing.employment_type = item.get("employment_type")
            published_at = parse_datetime(item.get("published_at"))
            if published_at is not None:
                existing.published_at = published_at
            for field in (
                "experience_text", "min_experience_years", "education_text",
                "required_skills", "salary_min_monthly_inr", "salary_max_monthly_inr",
                "stipend_monthly_inr", "compensation_disclosed", "bond_months",
                "bond_penalty_inr",
            ):
                value = item.get(field)
                if value is not None and (field != "required_skills" or value):
                    setattr(existing, field, value)
            duplicates += 1
            continue

        location = item["location"]
        remote = "remote" in location.lower()
        remote_countries = ["India"] if remote and "india" in location.lower() else []
        db.add(JobListing(
            source_key=source_key, source_kind=kind, source_board=board_key,
            external_id=item["external_id"], source_url=item["source_url"],
            title=item["title"], company_name=company_label, location=location,
            remote=remote, remote_countries=remote_countries,
            employment_type=item.get("employment_type"),
            experience_text=item.get("experience_text"),
            min_experience_years=item.get("min_experience_years"),
            education_text=item.get("education_text"),
            required_skills=item.get("required_skills") or [],
            salary_min_monthly_inr=item.get("salary_min_monthly_inr"),
            salary_max_monthly_inr=item.get("salary_max_monthly_inr"),
            stipend_monthly_inr=item.get("stipend_monthly_inr"),
            compensation_disclosed=bool(item.get("compensation_disclosed", False)),
            bond_months=item.get("bond_months"),
            bond_penalty_inr=item.get("bond_penalty_inr"),
            description=item["description"],
            published_at=parse_datetime(item.get("published_at")), active=True, last_verified_at=now,
        ))
        inserted += 1

    known_jobs = list(db.scalars(select(JobListing).where(
        JobListing.source_kind == kind, JobListing.source_board == board_key
    )))
    for known in known_jobs:
        if known.external_id not in fetched_ids:
            known.active = False
            known.last_verified_at = now
    db.commit()
    return IngestResult(
        source=kind, fetched=len(fetched), inserted=inserted,
        duplicates=duplicates, skipped=skipped,
    )


@router.get("/sources", response_model=list[JobSourceRead])
def list_sources(db: Session = Depends(get_db)):
    return list(db.scalars(select(JobSource).where(JobSource.owner_id == current_user_id()).order_by(JobSource.company_name.asc())))


@router.post("/sources", response_model=JobSourceRead, status_code=201)
def register_source(payload: JobSourceCreate, db: Session = Depends(get_db)):
    _validate_board(payload.kind, payload.board_key)
    _check_saved_board_capacity(db, current_user_id(), payload.kind, payload.board_key)
    source = db.scalar(select(JobSource).where(
        JobSource.owner_id == current_user_id(), JobSource.kind == payload.kind, JobSource.board_key == payload.board_key
    ))
    if source is None:
        source = JobSource(
            owner_id=current_user_id(), kind=payload.kind, board_key=payload.board_key,
            company_name=payload.company_name.strip() or payload.board_key,
            enabled=payload.enabled,
        )
        db.add(source)
    else:
        source.company_name = payload.company_name.strip() or payload.board_key
        source.enabled = payload.enabled
    db.commit()
    db.refresh(source)
    return source


@router.patch("/sources/{source_id}", response_model=JobSourceRead)
def update_source(source_id: int, payload: JobSourceUpdate, db: Session = Depends(get_db)):
    source = db.scalar(select(JobSource).where(JobSource.id == source_id, JobSource.owner_id == current_user_id()))
    if source is None:
        raise HTTPException(status_code=404, detail="Job board not found.")
    if payload.enabled is not None:
        source.enabled = payload.enabled
    db.commit()
    db.refresh(source)
    return source


@router.delete("/sources/{source_id}")
def delete_source(source_id: int, db: Session = Depends(get_db)):
    source = db.scalar(select(JobSource).where(
        JobSource.id == source_id,
        JobSource.owner_id == current_user_id(),
    ))
    if source is None:
        raise HTTPException(status_code=404, detail="Job board not found.")
    db.delete(source)
    db.commit()
    return {"deleted": True}


@router.post("/sources/{kind}/{board_key}/ingest", response_model=IngestResult)
async def ingest_jobs(
    kind: str,
    board_key: str,
    company_name: str | None = Query(default=None, max_length=240),
    db: Session = Depends(get_db),
):
    company_label = company_name.strip() if company_name and company_name.strip() else board_key
    return await _ingest_board(kind, board_key, company_label, db, current_user_id())


@router.post("/sources/refresh")
async def refresh_registered_sources(db: Session = Depends(get_db)):
    source_query = select(JobSource).where(JobSource.enabled.is_(True))
    if current_user_id() != "system":
        source_query = source_query.where(JobSource.owner_id == current_user_id())
    sources = list(db.scalars(source_query.order_by(JobSource.id.asc())))
    results = []
    for source in sources:
        try:
            summary = await _ingest_board(
                source.kind, source.board_key, source.company_name, db, source.owner_id
            )
            results.append({
                "source_id": source.id, "company_name": source.company_name,
                "status": "success", **summary.model_dump(),
            })
        except HTTPException as exc:
            db.rollback()
            results.append({
                "source_id": source.id, "company_name": source.company_name,
                "status": "failed", "detail": exc.detail,
            })
    return {
        "refreshed": sum(item["status"] == "success" for item in results),
        "failed": sum(item["status"] == "failed" for item in results),
        "results": results,
    }


@router.post("/companies/research", response_model=CompanyResearchRead, status_code=201)
def create_company_research(payload: CompanyResearchCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    data["source_urls"] = [str(url) for url in payload.source_urls]
    research = CompanyResearch(owner_id=current_user_id(), **data)
    db.add(research)
    db.commit()
    db.refresh(research)
    return research


@router.get("/companies/research", response_model=list[CompanyResearchRead])
def list_company_research(company_name: str | None = None, db: Session = Depends(get_db)):
    query = select(CompanyResearch).where(CompanyResearch.owner_id == current_user_id()).order_by(CompanyResearch.created_at.desc())
    if company_name:
        query = query.where(func.lower(CompanyResearch.company_name) == company_name.lower())
    return list(db.scalars(query.limit(200)))


@router.post("/contacts", response_model=RecruiterContactRead, status_code=201)
def create_contact(payload: RecruiterContactCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    data["linkedin_url"] = str(payload.linkedin_url) if payload.linkedin_url else None
    data["evidence_url"] = str(payload.evidence_url)
    if data["public_email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", data["public_email"]):
        raise HTTPException(status_code=422, detail="Enter a valid publicly listed professional email.")
    contact = RecruiterContact(owner_id=current_user_id(), **data, verified=False)
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


@router.get("/contacts", response_model=list[RecruiterContactRead])
def list_contacts(company_name: str | None = None, db: Session = Depends(get_db)):
    query = select(RecruiterContact).where(RecruiterContact.owner_id == current_user_id()).order_by(RecruiterContact.created_at.desc())
    if company_name:
        query = query.where(func.lower(RecruiterContact.company_name) == company_name.lower())
    return list(db.scalars(query.limit(200)))


@router.patch("/contacts/{contact_id}/verification", response_model=RecruiterContactRead)
def verify_contact(contact_id: int, payload: ContactVerification, db: Session = Depends(get_db)):
    contact = db.scalar(select(RecruiterContact).where(RecruiterContact.id == contact_id, RecruiterContact.owner_id == current_user_id()))
    if contact is None:
        raise HTTPException(status_code=404, detail="Contact not found.")
    if payload.verified and not contact.public_email:
        raise HTTPException(status_code=409, detail="A contact without a public email cannot be email-verified.")
    contact.verified = payload.verified
    db.commit()
    db.refresh(contact)
    return contact


@router.post("/jobs/{job_id}/email-drafts", response_model=EmailDraftRead, status_code=201)
async def create_email_draft(job_id: int, payload: EmailDraftRequest, db: Session = Depends(get_db)):
    job = db.get(JobListing, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    owner_id = current_user_id()
    profile = ensure_default_profile(db, owner_id)
    research = db.scalar(
        select(CompanyResearch)
        .where(CompanyResearch.owner_id == owner_id, func.lower(CompanyResearch.company_name) == job.company_name.lower())
        .order_by(CompanyResearch.created_at.desc())
    )
    if research is None:
        raise HTTPException(status_code=409, detail="Add source-backed company research before generating an email.")
    contact = None
    if payload.contact_id is not None:
        contact = db.scalar(select(RecruiterContact).where(RecruiterContact.id == payload.contact_id, RecruiterContact.owner_id == owner_id))
        if contact is None or contact.company_name.lower() != job.company_name.lower():
            raise HTTPException(status_code=404, detail="Matching company contact not found.")
    try:
        subject, body, recommended_resume = generate_personalized_email(profile, job, research, contact)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Email generation provider request failed.") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Email generation returned an invalid response.") from exc
    draft = EmailDraft(
        owner_id=owner_id, job_id=job.id, contact_id=contact.id if contact else None,
        recipient=contact.public_email if contact and contact.verified else None,
        subject=subject, body=body, status="Draft", resume_attachment_required=True,
        recommended_resume=recommended_resume,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/email-drafts", response_model=list[EmailDraftRead])
def list_email_drafts(db: Session = Depends(get_db)):
    return list(db.scalars(select(EmailDraft).where(EmailDraft.owner_id == current_user_id()).order_by(EmailDraft.created_at.desc()).limit(200)))


@router.put("/email-drafts/{draft_id}", response_model=EmailDraftRead)
def update_email_draft(draft_id: int, payload: EmailDraftUpdate, db: Session = Depends(get_db)):
    draft = db.scalar(select(EmailDraft).where(EmailDraft.id == draft_id, EmailDraft.owner_id == current_user_id()))
    if draft is None:
        raise HTTPException(status_code=404, detail="Email draft not found.")
    if draft.status != "Draft":
        raise HTTPException(status_code=409, detail="Only drafts can be edited. Create a new draft to revise an approved email.")
    draft.subject = payload.subject
    draft.body = payload.body
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/email-drafts/{draft_id}/approve", response_model=EmailDraftRead)
def approve_email_draft(draft_id: int, db: Session = Depends(get_db)):
    draft = db.scalar(select(EmailDraft).where(EmailDraft.id == draft_id, EmailDraft.owner_id == current_user_id()))
    if draft is None:
        raise HTTPException(status_code=404, detail="Email draft not found.")
    if draft.status != "Draft":
        raise HTTPException(status_code=409, detail="Only a draft can be approved.")
    if draft.contact_id is None:
        raise HTTPException(status_code=409, detail="Add and verify a recruiter email before approval.")
    contact = db.scalar(select(RecruiterContact).where(RecruiterContact.id == draft.contact_id, RecruiterContact.owner_id == current_user_id()))
    if contact is None or not contact.verified or not contact.public_email:
        raise HTTPException(status_code=409, detail="The recipient email is not verified.")
    draft.recipient = contact.public_email
    draft.status = "Approved"
    draft.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/applications", response_model=list[ApplicationRead])
def list_applications(db: Session = Depends(get_db)):
    return list(db.scalars(select(Application).where(Application.owner_id == current_user_id()).order_by(Application.created_at.desc())))


@router.post("/applications", response_model=ApplicationRead, status_code=201)
def create_application(payload: ApplicationCreate, db: Session = Depends(get_db)):
    if payload.status not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="Unsupported application status.")
    owner_id = current_user_id()
    account = db.scalar(select(UserAccount).where(UserAccount.uid == owner_id).with_for_update())
    if account is None or account.status != "active":
        raise HTTPException(status_code=403, detail="An active account is required.")
    active_limit = max(0, settings.free_active_application_limit)
    if payload.status not in {"Rejected", "Closed"} and active_limit == 0:
        raise HTTPException(status_code=503, detail="Application tracking is paused for this plan.")
    active_count = db.scalar(select(func.count(Application.id)).where(
        Application.owner_id == owner_id, Application.status.notin_(["Rejected", "Closed"])
    )) or 0
    if payload.status not in {"Rejected", "Closed"} and active_count >= active_limit:
        raise HTTPException(status_code=429, detail=f"Your free application limit ({active_limit} active applications) has been reached.")
    if db.get(JobListing, payload.job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    application = Application(owner_id=owner_id, **payload.model_dump())
    db.add(application)
    try:
        db.flush()
        db.add(ApplicationEvent(
            application_id=application.id, previous_status=None,
            new_status=application.status, note="Application record created.",
        ))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="An application already exists for this job.") from exc
    db.refresh(application)
    return application


@router.patch("/applications/{application_id}", response_model=ApplicationRead)
def update_application(application_id: int, payload: ApplicationUpdate, db: Session = Depends(get_db)):
    owner_id = current_user_id()
    account = db.scalar(select(UserAccount).where(UserAccount.uid == owner_id).with_for_update())
    if account is None or account.status != "active":
        raise HTTPException(status_code=403, detail="An active account is required.")
    application = db.scalar(select(Application).where(Application.id == application_id, Application.owner_id == owner_id))
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    changes: dict[str, Any] = payload.model_dump(exclude_unset=True)
    if changes.get("status") and changes["status"] not in ALLOWED_STATUSES:
        raise HTTPException(status_code=422, detail="Unsupported application status.")
    previous_status = application.status
    new_status = changes.get("status", previous_status)
    active_limit = max(0, settings.free_active_application_limit)
    if previous_status in {"Rejected", "Closed"} and new_status not in {"Rejected", "Closed"}:
        active_count = db.scalar(select(func.count(Application.id)).where(
            Application.owner_id == owner_id,
            Application.status.notin_(["Rejected", "Closed"]),
        )) or 0
        if active_limit == 0 or active_count >= active_limit:
            raise HTTPException(status_code=429, detail=f"Your free application limit ({active_limit} active applications) has been reached.")
    for key, value in changes.items():
        setattr(application, key, value)
    if application.status != previous_status:
        db.add(ApplicationEvent(
            application_id=application.id, previous_status=previous_status,
            new_status=application.status, note="Status updated manually.",
        ))
    db.commit()
    db.refresh(application)
    return application


@router.get("/applications/{application_id}/events", response_model=list[ApplicationEventRead])
def application_events(application_id: int, db: Session = Depends(get_db)):
    if db.scalar(select(Application.id).where(Application.id == application_id, Application.owner_id == current_user_id())) is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    query = select(ApplicationEvent).where(
        ApplicationEvent.application_id == application_id
    ).order_by(ApplicationEvent.created_at.asc())
    return list(db.scalars(query))


@router.post("/applications/{application_id}/follow-ups", response_model=FollowUpRead, status_code=201)
def create_follow_up(application_id: int, payload: FollowUpCreate, db: Session = Depends(get_db)):
    application = db.scalar(select(Application).where(Application.id == application_id, Application.owner_id == current_user_id()))
    if application is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    if payload.due_at.tzinfo is None:
        raise HTTPException(status_code=422, detail="Follow-up date must include a timezone.")
    follow_up = FollowUp(application_id=application_id, **payload.model_dump())
    application.follow_up_at = payload.due_at
    db.add(follow_up)
    db.commit()
    db.refresh(follow_up)
    return follow_up


@router.get("/applications/{application_id}/follow-ups", response_model=list[FollowUpRead])
def list_follow_ups(application_id: int, db: Session = Depends(get_db)):
    if db.scalar(select(Application.id).where(Application.id == application_id, Application.owner_id == current_user_id())) is None:
        raise HTTPException(status_code=404, detail="Application not found.")
    query = select(FollowUp).where(
        FollowUp.application_id == application_id
    ).order_by(FollowUp.due_at.asc())
    return list(db.scalars(query))


@router.post("/follow-ups/{follow_up_id}/complete", response_model=FollowUpRead)
def complete_follow_up(follow_up_id: int, db: Session = Depends(get_db)):
    follow_up = db.scalar(select(FollowUp).join(Application).where(FollowUp.id == follow_up_id, Application.owner_id == current_user_id()))
    if follow_up is None:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    follow_up.completed = True
    db.commit()
    db.refresh(follow_up)
    return follow_up
