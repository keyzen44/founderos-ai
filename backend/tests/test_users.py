from tests.helpers import STRONG_PASSWORD, error_code, get, login, new_client, patch, put, register


def test_profile_update_persists_and_validates():
    c = new_client()
    register(c, name="Asha Founder")
    r = patch(c, "/users/me", {"full_name": "  Asha Rao  "})
    assert r.status_code == 200
    assert r.json()["data"]["user"]["full_name"] == "Asha Rao"
    assert get(c, "/auth/me").json()["data"]["user"]["full_name"] == "Asha Rao"
    blank = patch(c, "/users/me", {"full_name": "   "})
    assert blank.status_code == 422


def test_settings_default_to_asia_kolkata():
    c = new_client()
    register(c)
    r = get(c, "/users/me/settings")
    assert r.status_code == 200
    assert r.json()["data"]["timezone"] == "Asia/Kolkata"


def test_settings_reject_unknown_timezone_and_accept_valid_one():
    c = new_client()
    register(c)
    bad = put(c, "/users/me/settings", {"timezone": "Mars/Olympus"})
    assert bad.status_code == 422
    good = put(c, "/users/me/settings", {"timezone": "Europe/Amsterdam"})
    assert good.status_code == 200
    assert get(c, "/users/me/settings").json()["data"]["timezone"] == "Europe/Amsterdam"


def test_change_password_requires_correct_current_password():
    c = new_client()
    register(c)
    r = put(c, "/users/me/password", {"current_password": "not-the-password", "new_password": "brand-new-passphrase-99"})
    assert r.status_code == 400
    assert error_code(r) == "INVALID_CURRENT_PASSWORD"


def test_change_password_rejects_reuse_and_weak_values():
    c = new_client()
    register(c)
    same = put(c, "/users/me/password", {"current_password": STRONG_PASSWORD, "new_password": STRONG_PASSWORD})
    assert same.status_code == 422
    weak = put(c, "/users/me/password", {"current_password": STRONG_PASSWORD, "new_password": "short"})
    assert weak.status_code == 422


def test_change_password_keeps_current_session_and_ends_others():
    first = new_client()
    register(first)
    second = new_client()
    login(second)
    r = put(first, "/users/me/password", {"current_password": STRONG_PASSWORD, "new_password": "brand-new-passphrase-99"})
    assert r.status_code == 200
    assert get(first, "/auth/me").status_code == 200
    assert get(second, "/auth/me").status_code == 401
    assert login(new_client(), password="brand-new-passphrase-99").status_code == 200


def test_profile_mutations_require_csrf_and_a_session():
    anon = new_client()
    assert patch(anon, "/users/me", {"full_name": "X"}).status_code == 401
    c = new_client()
    register(c)
    r = patch(c, "/users/me", {"full_name": "No Token"}, csrf=False)
    assert r.status_code == 403
    assert error_code(r) == "CSRF_FAILED"
