from datetime import timedelta

from sqlalchemy import select, update

from app.core.time import utcnow
from app.database import SessionLocal
from app.models import AuditLog, PasswordResetToken, User, UserSession
from tests.helpers import (
    SESSION_COOKIE,
    STRONG_PASSWORD,
    error_code,
    get,
    login,
    new_client,
    post,
    register,
)


def _set_user(email, **fields):
    with SessionLocal() as db:
        db.execute(update(User).where(User.email == email).values(**fields))
        db.commit()


def _set_sessions(**fields):
    with SessionLocal() as db:
        db.execute(update(UserSession).values(**fields))
        db.commit()


# --- registration -----------------------------------------------------------

def test_first_account_becomes_founder_and_is_signed_in():
    c = new_client()
    r = register(c)
    assert r.status_code == 201
    user = r.json()["data"]["user"]
    assert user["role"] == "FOUNDER"
    assert "password" not in user and "password_hash" not in user
    assert c.cookies.get(SESSION_COOKIE)
    me = get(c, "/auth/me").json()["data"]
    assert "users:read" in me["permissions"]


def test_later_accounts_are_team_members_regardless_of_request():
    register(new_client(), "founder@example.com")
    c = new_client()
    r = post(c, "/auth/register", {"email": "member@example.com", "full_name": "Ravi Member", "password": STRONG_PASSWORD, "role": "FOUNDER"})
    assert r.status_code == 201
    assert r.json()["data"]["user"]["role"] == "TEAM_MEMBER"


def test_duplicate_email_is_rejected():
    register(new_client())
    r = register(new_client())
    assert r.status_code == 409
    assert error_code(r) == "CONFLICT"


def test_email_is_normalised_on_registration_and_login():
    register(new_client(), "Founder@Example.com")
    r = login(new_client(), "founder@EXAMPLE.com")
    assert r.status_code == 200
    assert r.json()["data"]["user"]["email"] == "founder@example.com"


def test_weak_password_is_rejected_with_field_detail():
    r = register(new_client(), password="short")
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "password" for d in body["details"])


def test_password_longer_than_bcrypt_limit_is_rejected():
    r = register(new_client(), password="a" * 73)
    assert r.status_code == 422


def test_invalid_email_is_rejected():
    r = register(new_client(), email="not-an-email")
    assert r.status_code == 422


def test_state_changing_request_without_csrf_token_is_rejected():
    c = new_client()
    r = c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "x"})
    assert r.status_code == 403
    assert error_code(r) == "CSRF_FAILED"


def test_csrf_token_must_match_cookie():
    c = new_client()
    c.get("/api/v1/auth/csrf")
    r = c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "x"}, headers={"X-CSRF-Token": "forged-value"})
    assert r.status_code == 403
    assert error_code(r) == "CSRF_FAILED"


# --- sign-in ----------------------------------------------------------------

def test_login_sets_http_only_same_site_session_cookie():
    register(new_client())
    r = login(new_client())
    assert r.status_code == 200
    set_cookie = r.headers["set-cookie"]
    assert f"{SESSION_COOKIE}=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "samesite=lax" in set_cookie.lower()


def test_invalid_credentials_give_the_same_generic_message():
    register(new_client())
    wrong_password = login(new_client(), password="this-is-the-wrong-one")
    unknown_email = login(new_client(), email="nobody@example.com")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert error_code(wrong_password) == error_code(unknown_email) == "INVALID_CREDENTIALS"
    assert wrong_password.json()["error"]["message"] == unknown_email.json()["error"]["message"]


def test_account_locks_after_repeated_failures_even_for_correct_password():
    register(new_client())
    for _ in range(5):
        assert login(new_client(), password="wrong-password-value").status_code == 401
    locked = login(new_client())
    assert locked.status_code == 423
    assert error_code(locked) == "ACCOUNT_LOCKED"

    _set_user("founder@example.com", locked_until=utcnow() - timedelta(minutes=1))
    assert login(new_client()).status_code == 200


def test_disabled_account_cannot_sign_in():
    register(new_client())
    _set_user("founder@example.com", is_active=False)
    r = login(new_client())
    assert r.status_code == 403
    assert error_code(r) == "ACCOUNT_DISABLED"


# --- sessions ---------------------------------------------------------------

def test_protected_endpoints_require_a_session():
    c = new_client()
    assert error_code(get(c, "/auth/me")) == "NOT_AUTHENTICATED"
    assert get(c, "/users").status_code == 401


def test_logout_revokes_the_session_server_side():
    register(new_client())
    browser = new_client()
    login(browser)
    old_token = browser.cookies.get(SESSION_COOKIE)
    assert post(browser, "/auth/logout").status_code == 200

    replay = new_client()
    replay.cookies.set(SESSION_COOKIE, old_token)
    assert get(replay, "/auth/me").status_code == 401


def test_idle_timeout_expires_session():
    register(new_client())
    browser = new_client()
    login(browser)
    _set_sessions(idle_expires_at=utcnow() - timedelta(minutes=1))
    r = get(browser, "/auth/me")
    assert r.status_code == 401
    assert error_code(r) == "SESSION_EXPIRED"


def test_absolute_timeout_expires_session_even_when_active():
    register(new_client())
    browser = new_client()
    login(browser)
    _set_sessions(absolute_expires_at=utcnow() - timedelta(minutes=1), idle_expires_at=utcnow() + timedelta(hours=1))
    assert error_code(get(browser, "/auth/me")) == "SESSION_EXPIRED"


def test_session_token_is_stored_only_as_a_hash():
    browser = new_client()
    register(browser)
    raw = browser.cookies.get(SESSION_COOKIE)
    with SessionLocal() as db:
        stored = [row.token_hash for row in db.scalars(select(UserSession))]
    assert stored and raw not in stored


def test_disabled_account_loses_access_on_existing_session():
    register(new_client())
    browser = new_client()
    login(browser)
    _set_user("founder@example.com", is_active=False)
    assert get(browser, "/auth/me").status_code == 401


# --- password reset ---------------------------------------------------------

def _request_reset(email):
    return post(new_client(), "/auth/password-reset-request", {"email": email})


def test_password_reset_flow_end_to_end():
    register(new_client())
    old_session = new_client()
    login(old_session)

    r = _request_reset("founder@example.com")
    assert r.status_code == 202
    token = r.json()["data"]["reset_token"]

    new_password = "brand-new-passphrase-99"
    done = post(new_client(), "/auth/password-reset", {"token": token, "password": new_password})
    assert done.status_code == 200

    assert login(new_client(), password=STRONG_PASSWORD).status_code == 401
    assert login(new_client(), password=new_password).status_code == 200
    assert error_code(get(old_session, "/auth/me")) == "NOT_AUTHENTICATED"

    reused = post(new_client(), "/auth/password-reset", {"token": token, "password": "another-passphrase-7"})
    assert reused.status_code == 400
    assert error_code(reused) == "INVALID_RESET_TOKEN"


def test_reset_request_for_unknown_email_reveals_nothing():
    register(new_client())
    known = _request_reset("founder@example.com")
    unknown = _request_reset("nobody@example.com")
    assert known.status_code == unknown.status_code == 202
    assert known.json()["data"]["message"] == unknown.json()["data"]["message"]
    assert "reset_token" in known.json()["data"]
    assert "reset_token" not in unknown.json()["data"]


def test_expired_reset_token_is_rejected():
    register(new_client())
    token = _request_reset("founder@example.com").json()["data"]["reset_token"]
    with SessionLocal() as db:
        db.execute(update(PasswordResetToken).values(expires_at=utcnow() - timedelta(minutes=1)))
        db.commit()
    r = post(new_client(), "/auth/password-reset", {"token": token, "password": "brand-new-passphrase-99"})
    assert r.status_code == 400


def test_new_reset_request_invalidates_older_links():
    register(new_client())
    first = _request_reset("founder@example.com").json()["data"]["reset_token"]
    second = _request_reset("founder@example.com").json()["data"]["reset_token"]
    assert post(new_client(), "/auth/password-reset", {"token": first, "password": "brand-new-passphrase-99"}).status_code == 400
    assert post(new_client(), "/auth/password-reset", {"token": second, "password": "brand-new-passphrase-99"}).status_code == 200


# --- rate limiting and audit ------------------------------------------------

def test_login_attempts_are_rate_limited_per_client():
    codes = []
    for i in range(11):
        codes.append(login(new_client(), email=f"nobody{i}@example.com").status_code)
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_audit_log_records_auth_events_without_secrets():
    register(new_client())
    login(new_client(), password="wrong-password-value")
    login(new_client())
    with SessionLocal() as db:
        rows = list(db.scalars(select(AuditLog)))
    actions = {row.action for row in rows}
    assert {"auth.registered", "auth.login_failed", "auth.login_succeeded"} <= actions
    for row in rows:
        blob = row.details_json or ""
        assert STRONG_PASSWORD not in blob
        assert "wrong-password-value" not in blob
