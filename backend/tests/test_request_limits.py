"""Oversized request bodies are refused before the application reads them."""

from app.config import settings
from app.core.limits import BodySizeLimitMiddleware
from tests.helpers import new_client, post, register


def test_declared_oversize_body_is_refused(client, monkeypatch):
    register(client, "founder@example.com", name="Founder")
    r = post(client, "/tasks", {"title": "x" * (settings.max_request_bytes + 10)})
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_body_without_length_header_is_still_limited(client):
    """A streamed body has no Content-Length, so the limit must count the bytes as they arrive."""
    register(client, "founder@example.com", name="Founder")
    token = client.get("/api/v1/auth/csrf").json()["data"]["csrf_token"]
    chunk = b"x" * (1024 * 1024)

    def stream():
        yield b'{"title": "'
        for _ in range(settings.max_request_bytes // len(chunk) + 2):
            yield chunk
        yield b'"}'

    r = client.post(
        "/api/v1/tasks",
        content=stream(),
        headers={"Content-Type": "application/json", "X-CSRF-Token": token},
    )
    assert "content-length" not in {k.lower() for k in r.request.headers.keys()}
    assert r.status_code == 413


def test_normal_requests_pass(client):
    register(client, "founder@example.com", name="Founder")
    r = post(client, "/tasks", {"title": "Small enough"})
    assert r.status_code in (200, 201)


def test_malformed_length_is_refused():
    sent = []

    async def app(scope, receive, send):  # the inner app must not run
        raise AssertionError("inner app should not be called")

    import asyncio

    middleware = BodySizeLimitMiddleware(app, max_bytes=100)

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {"type": "http", "headers": [(b"content-length", b"not-a-number")]}
    asyncio.run(middleware(scope, receive, send))
    assert sent[0]["status"] == 413
