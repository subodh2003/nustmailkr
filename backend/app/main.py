from contextlib import asynccontextmanager
import secrets

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.auth import reset_current_user, set_current_user, verify_firebase_id_token
from app.core.config import settings
from app.db import SessionLocal
from app.models import UserAccount
from app.gmail_api import router as gmail_router
import app.models  # noqa: F401


SCHEDULED_PATHS = {"/api/sources/refresh", "/api/jobs/evaluate-all"}
PUBLIC_PATHS = {"/health", "/api/integrations/gmail/callback"}


def preview_uid_allowed(uid: str) -> bool:
    return uid in settings.preview_uid_allowlist


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env == "production":
        if not settings.firebase_project_id or not settings.firebase_service_account_json:
            raise RuntimeError("Firebase project ID and service-account JSON are required in production.")
        if not settings.app_access_token:
            raise RuntimeError("APP_ACCESS_TOKEN must be configured for scheduled maintenance jobs.")
        if settings.terms_version == "draft" or settings.privacy_version == "draft":
            raise RuntimeError("Final Terms and Privacy Policy versions are required before public launch.")
    elif settings.app_env == "preview":
        if not settings.firebase_project_id or not settings.firebase_service_account_json:
            raise RuntimeError("Firebase project ID and service-account JSON are required in preview.")
        if not settings.preview_uid_allowlist:
            raise RuntimeError("PREVIEW_ALLOWED_UIDS must contain at least one Firebase UID.")
        if not settings.sqlalchemy_database_url.startswith("postgresql+psycopg://"):
            raise RuntimeError("Preview requires a persistent PostgreSQL database.")
        if settings.terms_version != "draft" or settings.privacy_version != "draft":
            raise RuntimeError("The private preview must keep both policy versions set to draft.")
    yield


is_preview = settings.app_env == "preview"
app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    lifespan=lifespan,
    docs_url=None if is_preview else "/docs",
    redoc_url=None if is_preview else "/redoc",
    openapi_url=None if is_preview else "/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def require_account_auth(request: Request, call_next):
    path = request.url.path
    if request.method == "OPTIONS" or path in PUBLIC_PATHS or not path.startswith("/api/"):
        return await call_next(request)

    if settings.app_env == "development" and not settings.firebase_project_id:
        return await call_next(request)

    authorization = request.headers.get("authorization", "")
    scheduled = path in SCHEDULED_PATHS
    if (
        settings.app_env == "preview"
        and scheduled
        and settings.app_access_token
        and authorization.startswith("Bearer ")
        and secrets.compare_digest(authorization[7:], settings.app_access_token)
    ):
        return JSONResponse(
            {"detail": "Scheduled system access is disabled in the private preview."},
            status_code=403,
        )

    if scheduled and settings.app_access_token and authorization.startswith("Bearer ") and secrets.compare_digest(
        authorization[7:], settings.app_access_token
    ):
        tokens = set_current_user("system")
    else:
        if not authorization.startswith("Bearer "):
            return JSONResponse({"detail": "Sign in to access this account."}, status_code=401)
        try:
            decoded = verify_firebase_id_token(authorization[7:])
        except Exception as exc:
            status_code = getattr(exc, "status_code", 401)
            detail = getattr(exc, "detail", "Authentication failed.")
            return JSONResponse({"detail": detail}, status_code=status_code)
        if settings.app_env == "preview" and not preview_uid_allowed(decoded["uid"]):
            return JSONResponse(
                {"detail": "This private preview is restricted to an approved account."},
                status_code=403,
            )
        tokens = set_current_user(decoded["uid"], decoded.get("email", ""), decoded.get("auth_time"))
        if path not in {"/api/account/me", "/api/account/consent", "/api/account/export"}:
            with SessionLocal() as db:
                account = db.get(UserAccount, decoded["uid"])
                if account is None:
                    reset_current_user(tokens)
                    return JSONResponse({"detail": "Complete account setup before continuing."}, status_code=403)
                if account.status != "active":
                    reset_current_user(tokens)
                    return JSONResponse({"detail": "This account is not active."}, status_code=403)
                if settings.terms_version != "draft" and account.terms_version != settings.terms_version:
                    reset_current_user(tokens)
                    return JSONResponse({"detail": "Accept the updated Terms of Service to continue."}, status_code=428)
                if settings.privacy_version != "draft" and account.privacy_version != settings.privacy_version:
                    reset_current_user(tokens)
                    return JSONResponse({"detail": "Accept the updated Privacy Policy to continue."}, status_code=428)

    try:
        return await call_next(request)
    finally:
        reset_current_user(tokens)


app.include_router(router)
app.include_router(gmail_router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.app_env}
