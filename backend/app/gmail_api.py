import base64
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parseaddr
import secrets
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import current_user_id
from app.core.config import settings
from app.db import get_db
from app.models import EmailDraft, EmailHistory, IntegrationAccount, OAuthState, RecruiterContact, UserAccount

router = APIRouter()
GMAIL_SCOPES = [
    "openid",
    "email",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.metadata",
]
MAX_RESUME_BYTES = 5 * 1024 * 1024
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


def gmail_is_configured() -> bool:
    return all((
        settings.google_client_id,
        settings.google_client_secret,
        settings.google_redirect_uri,
        settings.app_secret_key,
        settings.token_encryption_key,
    ))


def _serializer() -> URLSafeTimedSerializer:
    if not settings.app_secret_key:
        raise HTTPException(status_code=503, detail="Gmail OAuth is not configured.")
    return URLSafeTimedSerializer(settings.app_secret_key, salt="gmail-oauth-state")


def _fernet() -> Fernet:
    if not settings.token_encryption_key:
        raise HTTPException(status_code=503, detail="Gmail token encryption is not configured.")
    try:
        return Fernet(settings.token_encryption_key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise HTTPException(status_code=503, detail="TOKEN_ENCRYPTION_KEY is invalid.") from exc


def _encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def _decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeEncodeError) as exc:
        raise HTTPException(status_code=503, detail="Stored Gmail credentials cannot be decrypted.") from exc


def _frontend_redirect(result: str) -> RedirectResponse:
    return RedirectResponse(
        url=f"{settings.frontend_url.rstrip('/')}/?gmail={result}",
        status_code=303,
    )


def _connected_account(db: Session, owner_id: str | None = None) -> IntegrationAccount:
    account = db.scalar(
        select(IntegrationAccount)
        .where(IntegrationAccount.provider == "gmail", IntegrationAccount.owner_id == (owner_id or current_user_id()))
        .order_by(IntegrationAccount.created_at.asc())
    )
    if account is None:
        raise HTTPException(status_code=409, detail="Connect a Gmail account first.")
    return account


async def _access_token(db: Session, account: IntegrationAccount) -> str:
    now = datetime.now(timezone.utc)
    expires_at = account.token_expires_at
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at > now + timedelta(seconds=60):
        return _decrypt(account.encrypted_access_token)
    if not account.encrypted_refresh_token:
        raise HTTPException(status_code=409, detail="Gmail token expired. Reconnect the account.")
    refresh_token = _decrypt(account.encrypted_refresh_token)
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            response = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
        except httpx.RequestError as exc:
            raise HTTPException(status_code=502, detail="Could not refresh the Gmail access token.") from exc
    if not response.is_success:
        raise HTTPException(status_code=502, detail="Google rejected the Gmail token refresh. Reconnect Gmail.")
    token_data = response.json()
    account.encrypted_access_token = _encrypt(token_data["access_token"])
    account.token_expires_at = now + timedelta(seconds=int(token_data.get("expires_in", 3600)))
    db.commit()
    return token_data["access_token"]


@router.get("/integrations/gmail/status")
def gmail_status(db: Session = Depends(get_db)):
    accounts = list(db.scalars(
        select(IntegrationAccount.account_email)
        .where(IntegrationAccount.provider == "gmail", IntegrationAccount.owner_id == current_user_id())
        .order_by(IntegrationAccount.created_at.asc())
    ))
    return {"configured": gmail_is_configured(), "connected_accounts": accounts}


@router.get("/integrations/gmail/connect")
def gmail_connect(db: Session = Depends(get_db)):
    if not gmail_is_configured():
        raise HTTPException(status_code=503, detail="Configure Gmail OAuth and token encryption settings first.")
    _fernet()
    now = datetime.now(timezone.utc).timestamp()
    nonce = secrets.token_urlsafe(32)
    db.query(OAuthState).filter(OAuthState.expires_at_epoch < now).delete()
    owner_id = current_user_id()
    db.add(OAuthState(state_nonce=nonce, owner_id=owner_id, expires_at_epoch=now + 600))
    db.commit()
    state = _serializer().dumps({"nonce": nonce, "owner_id": owner_id})
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(GMAIL_SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return {"authorization_url": f"{GOOGLE_AUTH_URL}?{urlencode(params)}"}


@router.get("/integrations/gmail/callback")
async def gmail_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    if error or not code or not state or not gmail_is_configured():
        return _frontend_redirect("error")
    try:
        payload = _serializer().loads(state, max_age=600)
    except BadSignature:
        return _frontend_redirect("error")
    nonce = payload.get("nonce") if isinstance(payload, dict) else None
    owner_id = payload.get("owner_id") if isinstance(payload, dict) else None
    saved_state = db.get(OAuthState, nonce) if isinstance(nonce, str) else None
    now = datetime.now(timezone.utc).timestamp()
    if saved_state is None or saved_state.owner_id != owner_id or saved_state.expires_at_epoch < now:
        return _frontend_redirect("error")
    db.delete(saved_state)
    db.commit()

    async with httpx.AsyncClient(timeout=20) as client:
        try:
            token_response = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            if not token_response.is_success:
                return _frontend_redirect("error")
            token_data = token_response.json()
            user_response = await client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {token_data['access_token']}"},
            )
            if not user_response.is_success:
                return _frontend_redirect("error")
        except (httpx.RequestError, KeyError, ValueError):
            return _frontend_redirect("error")

    account_email = user_response.json().get("email")
    if not account_email:
        return _frontend_redirect("error")
    account = db.scalar(select(IntegrationAccount).where(
        IntegrationAccount.provider == "gmail",
        IntegrationAccount.owner_id == owner_id,
        IntegrationAccount.account_email == account_email,
    ))
    refresh_token = token_data.get("refresh_token")
    if account is None and not refresh_token:
        return _frontend_redirect("error")
    if account is None:
        account = IntegrationAccount(owner_id=owner_id, provider="gmail", account_email=account_email)
        db.add(account)
    account.encrypted_access_token = _encrypt(token_data["access_token"])
    if refresh_token:
        account.encrypted_refresh_token = _encrypt(refresh_token)
    account.token_expires_at = datetime.now(timezone.utc) + timedelta(
        seconds=int(token_data.get("expires_in", 3600))
    )
    account.scopes = token_data.get("scope", "").split()
    db.commit()
    return _frontend_redirect("connected")


@router.delete("/integrations/gmail")
async def disconnect_gmail(db: Session = Depends(get_db)):
    account = db.scalar(
        select(IntegrationAccount)
        .where(
            IntegrationAccount.provider == "gmail",
            IntegrationAccount.owner_id == current_user_id(),
        )
        .order_by(IntegrationAccount.created_at.asc())
    )
    if account is None:
        raise HTTPException(status_code=404, detail="No Gmail account is connected.")

    encrypted_token = account.encrypted_refresh_token or account.encrypted_access_token
    revoked = False
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                "https://oauth2.googleapis.com/revoke",
                data={"token": _decrypt(encrypted_token)},
            )
        revoked = response.is_success
    except httpx.RequestError:
        revoked = False

    # Clear local credentials even if Google is unreachable. Users can revoke
    # the remaining grant manually through their Google Account settings.
    db.delete(account)
    db.commit()
    return {
        "disconnected": True,
        "google_access_revoked": revoked,
        "manual_revocation_url": None if revoked else "https://myaccount.google.com/connections",
    }


@router.post("/email-drafts/{draft_id}/resume")
async def upload_resume(
    draft_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    draft = db.scalar(select(EmailDraft).where(EmailDraft.id == draft_id, EmailDraft.owner_id == current_user_id()))
    if draft is None:
        raise HTTPException(status_code=404, detail="Email draft not found.")
    if draft.status not in {"Draft", "Approved"}:
        raise HTTPException(status_code=409, detail="Resume cannot be changed after the email is sent.")
    content = await file.read(MAX_RESUME_BYTES + 1)
    if len(content) > MAX_RESUME_BYTES:
        raise HTTPException(status_code=413, detail="Resume PDF must be 5 MB or smaller.")
    owner_id = current_user_id()
    account = db.scalar(select(UserAccount).where(UserAccount.uid == owner_id).with_for_update())
    if account is None or account.status != "active":
        raise HTTPException(status_code=403, detail="An active account is required.")
    storage_limit = max(0, settings.free_account_resume_storage_limit_bytes)
    storage_used = db.scalar(
        select(func.coalesce(func.sum(func.length(EmailDraft.resume_data)), 0)).where(
            EmailDraft.owner_id == owner_id, EmailDraft.resume_data.is_not(None)
        )
    ) or 0
    current_size = len(draft.resume_data or b"")
    if int(storage_used) - current_size + len(content) > storage_limit:
        raise HTTPException(
            status_code=413,
            detail="Your free account resume storage limit (25 MiB total) has been reached. Replace an existing attachment with a smaller PDF to free space before uploading another resume.",
        )
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="Upload a valid PDF resume.")
    filename = (file.filename or "resume.pdf").replace("\\", "/").split("/")[-1][:255]
    if not filename.lower().endswith(".pdf"):
        filename += ".pdf"
    draft.resume_filename = filename
    draft.resume_data = content
    db.commit()
    return {"id": draft.id, "resume_filename": draft.resume_filename}


@router.post("/email-drafts/{draft_id}/send")
async def send_approved_email(draft_id: int, db: Session = Depends(get_db)):
    owner_id = current_user_id()
    draft = db.scalar(select(EmailDraft).where(EmailDraft.id == draft_id, EmailDraft.owner_id == owner_id))
    if draft is None:
        raise HTTPException(status_code=404, detail="Email draft not found.")
    if draft.status != "Approved":
        raise HTTPException(status_code=409, detail="Only an explicitly approved draft can be sent.")
    if not draft.recipient or not draft.resume_data or not draft.resume_filename:
        raise HTTPException(status_code=409, detail="A verified recipient and PDF resume are required.")
    contact = db.scalar(select(RecruiterContact).where(
        RecruiterContact.id == draft.contact_id, RecruiterContact.owner_id == owner_id
    )) if draft.contact_id else None
    if contact is None or not contact.verified or contact.public_email != draft.recipient:
        raise HTTPException(status_code=409, detail="Recipient verification is missing or has changed.")

    limit = max(0, settings.free_daily_email_limit)
    if limit == 0:
        raise HTTPException(
            status_code=503,
            detail="Email sending is paused until a free per-account daily limit is configured.",
        )
    gmail_account = _connected_account(db, owner_id)
    access_token = await _access_token(db, gmail_account)

    # Lock the account row while reserving a quota slot so concurrent sends
    # from the same account cannot exceed the configured daily cap.
    account_record = db.scalar(
        select(UserAccount).where(UserAccount.uid == owner_id).with_for_update()
    )
    if account_record is None or account_record.status != "active":
        raise HTTPException(status_code=403, detail="An active account is required to send email.")
    limit = max(0, settings.free_daily_email_limit)
    if limit == 0:
        raise HTTPException(
            status_code=503,
            detail="Email sending is paused until a free per-account daily limit is configured.",
        )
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
    if sent_today >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Your free email limit ({limit} per day) has been reached. It resets at midnight UTC.",
        )
    draft = db.scalar(
        select(EmailDraft).where(EmailDraft.id == draft_id, EmailDraft.owner_id == owner_id)
        .execution_options(populate_existing=True)
    )
    if draft is None or draft.status != "Approved":
        raise HTTPException(status_code=409, detail="The draft is no longer approved for sending.")

    message = EmailMessage()
    message["To"] = draft.recipient
    message["From"] = gmail_account.account_email
    message["Subject"] = draft.subject
    message.set_content(draft.body)
    message.add_attachment(
        draft.resume_data,
        maintype="application",
        subtype="pdf",
        filename=draft.resume_filename,
    )
    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")

    draft.status = "Sending"
    attempt = EmailHistory(
        email_draft_id=draft.id,
        recipient=draft.recipient,
        subject=draft.subject,
        event_type="Sending",
    )
    db.add(attempt)
    db.commit()
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            response = await client.post(
                f"{GMAIL_API}/messages/send",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"raw": raw_message},
            )
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=502,
                detail="Gmail send result is uncertain. The draft is locked as Sending and its quota slot is reserved to prevent duplicates.",
            ) from exc
    if not response.is_success:
        draft.status = "Approved"
        db.delete(attempt)
        db.commit()
        raise HTTPException(status_code=502, detail="Gmail rejected the message. The draft remains approved.")
    result = response.json()
    draft.status = "Sent"
    draft.sent_at = datetime.now(timezone.utc)
    attempt.provider_message_id = result.get("id")
    attempt.provider_thread_id = result.get("threadId")
    attempt.event_type = "Sent"
    db.commit()
    return {"draft_id": draft.id, "message_id": result.get("id"), "thread_id": result.get("threadId")}

@router.post("/integrations/gmail/replies/sync")
async def sync_gmail_replies(db: Session = Depends(get_db)):
    account = _connected_account(db, current_user_id())
    access_token = await _access_token(db, account)
    sent_records = list(db.scalars(
        select(EmailHistory).join(EmailDraft).where(
            EmailDraft.owner_id == current_user_id(),
            EmailHistory.event_type == "Sent",
            EmailHistory.provider_thread_id.is_not(None),
        )
    ))
    threads: dict[str, int] = {}
    for record in sent_records:
        threads[record.provider_thread_id] = record.email_draft_id
    if not threads:
        return {"new_replies": 0}

    existing_ids = set(db.scalars(
        select(EmailHistory.provider_message_id).join(EmailDraft).where(
            EmailDraft.owner_id == current_user_id(), EmailHistory.provider_message_id.is_not(None)
        )
    ))
    added = 0
    async with httpx.AsyncClient(timeout=30) as client:
        for thread_id, draft_id in threads.items():
            try:
                response = await client.get(
                    f"{GMAIL_API}/threads/{thread_id}",
                    params={"format": "metadata", "metadataHeaders": ["From", "Subject", "Date"]},
                    headers={"Authorization": f"Bearer {access_token}"},
                )
            except httpx.RequestError as exc:
                raise HTTPException(status_code=502, detail="Gmail reply sync request failed.") from exc
            if not response.is_success:
                continue
            thread = response.json()
            for message in thread.get("messages", []):
                message_id = message.get("id")
                if not message_id or message_id in existing_ids:
                    continue
                headers = {
                    item.get("name", "").lower(): item.get("value", "")
                    for item in message.get("payload", {}).get("headers", [])
                }
                sender = parseaddr(headers.get("from", ""))[1].lower()
                if not sender or sender == account.account_email.lower():
                    continue
                try:
                    event_at = datetime.fromtimestamp(
                        int(message.get("internalDate", "0")) / 1000, tz=timezone.utc
                    )
                except (ValueError, TypeError, OSError):
                    event_at = datetime.now(timezone.utc)
                db.add(EmailHistory(
                    email_draft_id=draft_id,
                    provider_message_id=message_id,
                    provider_thread_id=thread_id,
                    recipient=sender,
                    subject=headers.get("subject", "(reply)"),
                    event_type="Reply",
                    event_at=event_at,
                ))
                existing_ids.add(message_id)
                added += 1
    db.commit()
    return {"new_replies": added}
