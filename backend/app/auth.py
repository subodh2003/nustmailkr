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


def current_user_id() -> str:
    return _user_id.get()


def current_user_email() -> str:
    return _user_email.get()


def set_current_user(uid: str, email: str = ""):
    return _user_id.set(uid), _user_email.set(email)


def reset_current_user(tokens) -> None:
    uid_token, email_token = tokens
    _user_id.reset(uid_token)
    _user_email.reset(email_token)


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    if not settings.firebase_project_id:
        raise HTTPException(status_code=503, detail="Firebase Authentication is not configured.")
    try:
        app_name = "nustmailkr-auth"
        try:
            app = firebase_admin.get_app(app_name)
        except ValueError:
            options = {"projectId": settings.firebase_project_id}
            if settings.firebase_service_account_json:
                service_account = json.loads(settings.firebase_service_account_json)
                credential = credentials.Certificate(service_account)
                app = firebase_admin.initialize_app(credential, options, name=app_name)
            else:
                app = firebase_admin.initialize_app(options=options, name=app_name)
        decoded = auth.verify_id_token(id_token, app=app, check_revoked=True)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Authentication token is invalid or expired.") from exc
    if not decoded.get("uid") or not decoded.get("email_verified"):
        raise HTTPException(status_code=403, detail="Verify your email address before using NustMail.")
    return decoded
