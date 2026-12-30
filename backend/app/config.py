"""Environment-driven application configuration.

All settings come from environment variables (see .env.example). Nothing here is
hardcoded as a secret, and defaults are safe for local development only.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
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

    # Security
    secret_key: str = Field(default="change-me-to-a-long-random-string")
    session_cookie_name: str = "founderos_session"
    session_expire_minutes: int = 720
    session_cookie_secure: bool = False
    session_cookie_httponly: bool = True
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    bcrypt_rounds: int = 12

    # Rate limiting
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60

    # AI / Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    ollama_timeout_seconds: int = 60
    ai_provider: Literal["ollama", "openai", "none"] = "ollama"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Research
    research_provider: Literal["tavily", "serper", "none"] = "none"
    tavily_api_key: str = ""
    serper_api_key: str = ""

    # Automation
    scheduler_enabled: bool = True
    scheduler_timezone: str = "Asia/Kolkata"

    # Optional email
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
