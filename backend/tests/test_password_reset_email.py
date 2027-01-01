"""Password-reset emails: sent only for real accounts, after the response, and without leaking the token to logs."""

import logging
import smtplib

import pytest

from app.config import settings
from app.services.auth import mailer
from tests.helpers import post, register


@pytest.fixture()
def smtp_on(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_from", "FounderOS <no-reply@example.com>")
    monkeypatch.setattr(settings, "frontend_origin", "https://app.example.test")
    sent = []
    monkeypatch.setattr("app.api.v1.auth.send_reset_email", lambda to, token: sent.append((to, token)))
    return sent


def test_reset_link_points_at_the_reset_page():
    assert mailer.reset_link("abc").endswith("/reset-password?token=abc")


def test_message_has_one_link_and_the_expiry(monkeypatch):
    monkeypatch.setattr(settings, "smtp_from", "no-reply@example.com")
    msg = mailer.build_reset_email("founder@example.com", "https://app.example.test/reset-password?token=t0k")
    body = msg.get_content()
    assert msg["To"] == "founder@example.com"
    assert body.count("https://app.example.test/reset-password?token=t0k") == 1
    assert f"expires in {settings.password_reset_minutes} minutes" in body


def test_send_uses_starttls_and_login(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            calls.append(("quit",))

        def starttls(self, context=None):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user))

        def send_message(self, msg):
            calls.append(("send", msg["To"]))

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "mailer")
    monkeypatch.setattr(settings, "smtp_password", "pw")
    mailer.send_reset_email("founder@example.com", "tok")
    assert calls == [
        ("connect", "smtp.example.test", 587),
        ("starttls",),
        ("login", "mailer"),
        ("send", "founder@example.com"),
        ("quit",),
    ]


def test_smtp_failure_is_logged_without_the_token(monkeypatch, caplog):
    class Broken:
        def __init__(self, *a, **k):
            raise smtplib.SMTPConnectError(421, b"service down tok-secret")

    monkeypatch.setattr(smtplib, "SMTP", Broken)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(settings, "smtp_from", "noreply@example.com")
    with caplog.at_level(logging.ERROR, logger="founderos.mailer"):
        mailer.send_reset_email("founder@example.com", "tok-secret")  # must not raise
    assert "could not be sent" in caplog.text
    assert "tok-secret" not in caplog.text


def test_request_sends_mail_for_a_real_account_only(client, smtp_on):
    register(client, "founder@example.com", "Stage3-test-pass!", "Founder")
    r = post(client, "/auth/password-reset-request", {"email": "Founder@Example.com"})
    assert r.status_code == 202
    assert r.json()["data"]["delivery"] == "email"
    assert [to for to, _ in smtp_on] == ["founder@example.com"]

    smtp_on.clear()
    r = post(client, "/auth/password-reset-request", {"email": "nobody@example.com"})
    assert r.status_code == 202
    assert smtp_on == []


def test_reset_is_not_sent_when_smtp_is_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    register(client, "founder@example.com", "Stage3-test-pass!", "Founder")
    r = post(client, "/auth/password-reset-request", {"email": "founder@example.com"})
    assert r.json()["data"]["delivery"] == "not_configured"


def test_no_connection_is_attempted_without_a_sender_address(monkeypatch, caplog):
    opened = []
    monkeypatch.setattr(smtplib, "SMTP", lambda *a, **k: opened.append(a))
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(settings, "smtp_from", "")
    monkeypatch.setattr(settings, "smtp_user", "")
    with caplog.at_level(logging.ERROR, logger="founderos.mailer"):
        mailer.send_reset_email("founder@example.com", "tok-secret")  # must not raise
    assert opened == []
    assert "SMTP_FROM or SMTP_USER must be set" in caplog.text
    assert "tok-secret" not in caplog.text
