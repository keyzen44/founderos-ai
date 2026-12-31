"""Tests for configuration loading and secret masking."""

from app.config import Settings


def test_settings_loads_defaults():
    s = Settings(_env_file=None)
    assert s.app_name == "FounderOS AI"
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


HARDENED = {
    "_env_file": None,
    "app_env": "production",
    "app_debug": False,
    "session_cookie_secure": True,
    "auth_expose_reset_token": False,  # the test environment turns this on
    "secret_key": "a-long-random-production-secret-value",
}


def test_production_requires_secret():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        Settings(**{**HARDENED, "secret_key": "change-me"})


def test_reset_token_exposure_is_forbidden_in_production():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="AUTH_EXPOSE_RESET_TOKEN"):
        Settings(**{**HARDENED, "auth_expose_reset_token": True})


def test_production_refuses_debug_mode():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="APP_DEBUG"):
        Settings(**{**HARDENED, "app_debug": True})


def test_production_requires_secure_cookies():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="SESSION_COOKIE_SECURE"):
        Settings(**{**HARDENED, "session_cookie_secure": False})


def test_hardened_production_settings_load():
    s = Settings(**HARDENED)
    assert s.is_production and not s.app_debug and s.session_cookie_secure
