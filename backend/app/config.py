"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Dellivery NDR Rescue"
    environment: str = Field(default="development", alias="ENVIRONMENT")
    debug: bool = Field(default=False, alias="DEBUG")

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/ndr_rescue",
        alias="DATABASE_URL",
    )

    tms_base_url: str = Field(
        default="https://d2fx6o52qv8n2b.cloudfront.net",
        alias="TMS_BASE_URL",
    )
    tms_api_key: str = Field(default="", alias="TMS_API_KEY")
    tms_rate_limit_per_min: int = Field(default=30, alias="TMS_RATE_LIMIT_PER_MIN")
    tms_timeout_seconds: float = Field(default=10.0, alias="TMS_TIMEOUT_SECONDS")

    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_base_url: str | None = Field(default=None, alias="LLM_BASE_URL")

    enable_eval_api: bool = Field(default=False, alias="ENABLE_EVAL_API")
    cors_origins: str = Field(
        default="http://localhost:5173",
        alias="CORS_ORIGINS",
    )
    secret_key: str = Field(default="change-me-in-production", alias="SECRET_KEY")
    static_dir: str | None = Field(default=None, alias="STATIC_DIR")

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Ensure postgres:// or postgresql:// URLs (e.g. Supabase/Render) use psycopg v3."""
        if not isinstance(value, str):
            return value
        v = value.strip()
        if v.startswith("postgres://"):
            return "postgresql+psycopg://" + v[len("postgres://") :]
        if v.startswith("postgresql://"):
            return "postgresql+psycopg://" + v[len("postgresql://") :]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
