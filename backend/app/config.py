"""Environment-driven application configuration.

All settings come from environment variables (see .env.example). Nothing here is
hardcoded as a secret, and defaults are safe for local development only.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "FounderOS AI"
    app_env: Literal["development", "staging", "production"] = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    frontend_origin: str = "http://localhost:5173"

    # Database
    database_url: str = "sqlite:///./data/founderos.db"

    # Security / sessions
    secret_key: str = Field(default="change-me-to-a-long-random-string")
    session_cookie_name: str = "founderos_session"
    session_expire_minutes: int = 720  # idle timeout, refreshed on activity
    session_absolute_hours: int = 168  # hard cap regardless of activity
    session_cookie_secure: bool = False
    session_cookie_httponly: bool = True
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    bcrypt_rounds: int = 12

    # Authentication policy
    auth_max_failed_logins: int = 5
    auth_lockout_minutes: int = 15
    password_reset_minutes: int = 30
    auth_rate_limit_attempts: int = 10
    auth_rate_limit_window_seconds: int = 60
    # Development/test only: returns the reset token in the API response because
    # no email delivery is configured yet. Forbidden in production.
    auth_expose_reset_token: bool = False

    # Largest request body accepted. Uploads are capped at 10 MB by their services.
    max_request_bytes: int = 12 * 1024 * 1024

    # Rate limiting (general)
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60

    # AI / Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    ollama_timeout_seconds: int = 60
    # Scheduled workflows. Tests switch this off so jobs never run in the background.
    automations_scheduler_enabled: bool = True
    ai_provider: Literal["ollama", "bundled", "openai", "none"] = "ollama"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Research
    research_provider: Literal["tavily", "serper", "none"] = "none"
    tavily_api_key: str = ""
    serper_api_key: str = ""

    # Optional email (delivery not yet implemented; reserved for Stage 9)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    @field_validator("secret_key")
    @classmethod
    def _secret_not_default_in_production(cls, v: str, info) -> str:
        if info.data.get("app_env") == "production" and v.startswith("change-me"):
            raise ValueError(
                "SECRET_KEY must be set to a strong random value in production"
            )
        return v

    @field_validator("auth_expose_reset_token")
    @classmethod
    def _no_reset_token_exposure_in_production(cls, v: bool, info) -> bool:
        if v and info.data.get("app_env") == "production":
            raise ValueError("AUTH_EXPOSE_RESET_TOKEN must be false in production")
        return v

    @model_validator(mode="after")
    def _production_must_be_hardened(self) -> "Settings":
        if self.app_env != "production":
            return self
        problems = []
        if self.app_debug:
            problems.append("APP_DEBUG must be false in production")
        if not self.session_cookie_secure:
            problems.append("SESSION_COOKIE_SECURE must be true in production (serve the app over HTTPS)")
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def database_url_hidden(self) -> str:
        """Database URL with credentials masked, safe for logs."""
        if "://" not in self.database_url:
            return self.database_url
        scheme, rest = self.database_url.split("://", 1)
        if "@" in rest:
            creds, host = rest.rsplit("@", 1)
            return f"{scheme}://***@{host}"
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
