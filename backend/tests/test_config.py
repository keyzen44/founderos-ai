"""Tests for configuration loading and secret masking."""

from app.config import Settings


def test_settings_loads_defaults():
    s = Settings(_env_file=None)
    assert s.app_name == "FounderOS AI"
    assert s.scheduler_timezone == "Asia/Kolkata"
    assert s.ollama_base_url.startswith("http")


def test_database_url_is_masked():
    s = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:secret@db:5432/founderos",
    )
    masked = s.database_url_hidden
    assert "secret" not in masked
    assert "***" in masked
    assert masked.endswith("db:5432/founderos")


def test_production_requires_secret():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", secret_key="change-me")


def test_reset_token_exposure_is_forbidden_in_production():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="a-long-random-production-secret-value",
            auth_expose_reset_token=True,
        )
