"""Test helpers for cookie-based, CSRF-protected API calls."""

from fastapi.testclient import TestClient

from app.main import app

CSRF_COOKIE = "founderos_csrf"
SESSION_COOKIE = "founderos_session"
STRONG_PASSWORD = "correct-horse-battery-42"


def new_client() -> TestClient:
    """A client with its own cookie jar, representing one browser."""
    return TestClient(app)


def ensure_csrf(client: TestClient) -> str:
    token = client.cookies.get(CSRF_COOKIE)
    if not token:
        token = client.get("/api/v1/auth/csrf").json()["data"]["csrf_token"]
    return token


def request(client: TestClient, method: str, url: str, json=None, csrf: bool = True):
    headers = {}
    if csrf:
        headers["X-CSRF-Token"] = ensure_csrf(client)
    return client.request(method, "/api/v1" + url, json=json, headers=headers)


def post(client, url, json=None, csrf=True):
    return request(client, "POST", url, json, csrf)


def put(client, url, json=None, csrf=True):
    return request(client, "PUT", url, json, csrf)


def patch(client, url, json=None, csrf=True):
    return request(client, "PATCH", url, json, csrf)


def delete(client, url, csrf=True):
    return request(client, "DELETE", url, None, csrf)


def get(client, url):
    return client.get("/api/v1" + url)


def register(client, email="founder@example.com", password=STRONG_PASSWORD, name="Asha Founder"):
    return post(client, "/auth/register", {"email": email, "full_name": name, "password": password})


def login(client, email="founder@example.com", password=STRONG_PASSWORD):
    return post(client, "/auth/login", {"email": email, "password": password})


def error_code(response) -> str:
    return response.json()["error"]["code"]
