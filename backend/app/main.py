from contextlib import asynccontextmanager
import secrets

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.core.config import settings
from app.db import SessionLocal
from app.gmail_api import router as gmail_router
from app.seed import ensure_default_profile
import app.models  # noqa: F401


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env == "production" and not settings.app_access_token:
        raise RuntimeError("APP_ACCESS_TOKEN must be configured in production.")
    with SessionLocal() as db:
        ensure_default_profile(db)
    yield


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def require_workspace_key(request: Request, call_next):
    public_paths = {"/health", "/api/integrations/gmail/callback"}
    if (
        settings.app_env != "production"
        or request.method == "OPTIONS"
        or request.url.path in public_paths
        or not request.url.path.startswith("/api/")
    ):
        return await call_next(request)
    expected = settings.app_access_token
    supplied = request.headers.get("authorization", "")
    if not expected or not supplied.startswith("Bearer ") or not secrets.compare_digest(
        supplied[7:], expected
    ):
        return JSONResponse({"detail": "Workspace access key is missing or invalid."}, status_code=401)
    return await call_next(request)


app.include_router(router)
app.include_router(gmail_router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "environment": settings.app_env}
