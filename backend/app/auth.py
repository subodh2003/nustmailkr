from __future__ import annotations

from contextvars import ContextVar
import json
from typing import Any

import firebase_admin
from firebase_admin import auth, credentials
from fastapi import HTTPException

from app.core.config import settings

_user_id: ContextVar[str] = ContextVar("nustmailkr_user_id", default="local")
_user_email: ContextVar[str] = ContextVar("nustmailkr_user_email", default="")
_auth_time: ContextVar[int | None] = ContextVar("nustmailkr_auth_time", default=None)


def current_user_id() -> str:
    return _user_id.get()


def current_user_email() -> str:
    return _user_email.get()


def current_user_auth_time() -> int | None:
    return _auth_time.get()


def set_current_user(uid: str, email: str = "", auth_time: int | None = None):
    return (
        _user_id.set(uid),
        _user_email.set(email),
        _auth_time.set(auth_time),
    )


def reset_current_user(tokens) -> None:
    uid_token, email_token, auth_time_token = tokens
    _user_id.reset(uid_token)
    _user_email.reset(email_token)
    _auth_time.reset(auth_time_token)


def firebase_app():
    if not settings.firebase_project_id:
        raise HTTPException(status_code=503, detail="Firebase Authentication is not configured.")
    app_name = "nustmailkr-auth"
    try:
        return firebase_admin.get_app(app_name)
    except ValueError:
        try:
            options = {"projectId": settings.firebase_project_id}
            if not settings.firebase_service_account_json:
                raise RuntimeError("Firebase service-account credentials are not configured.")
            service_account = json.loads(settings.firebase_service_account_json)
            credential = credentials.Certificate(service_account)
            return firebase_admin.initialize_app(credential, options, name=app_name)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Firebase Admin is not configured correctly.") from exc


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    try:
        decoded = auth.verify_id_token(id_token, app=firebase_app(), check_revoked=True)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Authentication token is invalid or expired.") from exc
    if not decoded.get("uid") or not decoded.get("email_verified"):
        raise HTTPException(status_code=403, detail="Verify your email address before using NustMail.")
    return decoded


def delete_firebase_user(uid: str) -> None:
    auth.delete_user(uid, app=firebase_app())
