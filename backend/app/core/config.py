from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_name: str = "Job Search Workspace"
    database_url: str = "sqlite:///./jobs.db"
    cors_origins: str = "http://localhost:5173"
    frontend_url: str = "http://localhost:5173"
    app_access_token: str | None = None
    firebase_project_id: str | None = None
    firebase_service_account_json: str | None = None
    preview_allowed_uids: str = ""
    terms_version: str = "draft"
    privacy_version: str = "draft"
    free_ai_daily_limit: int = 0
    free_daily_email_limit: int = 5
    free_saved_board_limit: int = 10
    free_active_application_limit: int = 50
    free_account_resume_storage_limit_bytes: int = 26214400
    global_ai_daily_limit: int = 0
    ollama_base_url: str = ""
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout_seconds: int = 30
    app_secret_key: str | None = None
    token_encryption_key: str | None = None
    google_client_id: str | None = None
    google_client_secret: str | None = None
    google_redirect_uri: str = "http://localhost:8000/api/integrations/gmail/callback"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def preview_uid_allowlist(self) -> set[str]:
        return {uid.strip() for uid in self.preview_allowed_uids.split(",") if uid.strip()}

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
