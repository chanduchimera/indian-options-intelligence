"""Environment-based application settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "IndianOptionsIntelligence"
    app_env: Literal["development", "test", "production"] = "development"
    debug: bool = True
    api_prefix: str = "/api/v1"

    # Database — PostgreSQL in Compose; SQLite allowed for local/agent fallback
    database_url: str = Field(
        default="sqlite+aiosqlite:///./dev.db",
        description="Async SQLAlchemy URL",
    )

    # Redis — optional in M1; auth sessions live in DB
    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = False

    # Auth / JWT
    jwt_secret_key: str = Field(
        default="DEV_ONLY_CHANGE_ME_IN_ENV_32CHARS_MIN",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    cookie_secure: bool = False  # True behind HTTPS in production
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    access_cookie_name: str = "ioi_access"
    refresh_cookie_name: str = "ioi_refresh"

    # CORS
    cors_origins: str = "http://localhost:3847,http://127.0.0.1:3847"

    # Seed admin (local/dev only)
    seed_admin_email: str = "admin@example.com"
    seed_admin_password: str = "ChangeMeAdmin!234"
    seed_admin_on_startup: bool = True

    backend_host: str = "0.0.0.0"
    backend_port: int = 8847

    # Market data — live paper pack (OI/VIX) + optional TradingView price check.
    # Never scrape TradingView or NSE. Kite remains optional later.
    market_data_mode: str = "live"  # live|tradingview|fixture|mock|kite
    tradingview_webhook_token: str | None = None
    # Path A — Zerodha Kite (also accepts APP_KITE_* via credentials helper)
    kite_api_key: str | None = None
    kite_api_secret: str | None = None
    kite_access_token: str | None = None


    @field_validator("cors_origins", mode="before")
    @classmethod
    def strip_origins(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
