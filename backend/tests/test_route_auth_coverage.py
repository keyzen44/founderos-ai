"""Every API route refuses anonymous callers, except the few public ones.

This is a guard against a new route being added without an authentication check.
"""

import re

import pytest
from fastapi.routing import APIRoute

from app.main import app

PUBLIC = {
    ("GET", "/api/v1/health"),
    ("GET", "/api/v1/health/ready"),
    ("GET", "/api/v1/auth/csrf"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/password-reset-request"),
    ("POST", "/api/v1/auth/password-reset"),
    ("POST", "/api/v1/auth/logout"),  # idempotent: signing out without a session is a no-op
}


def _routes():
    found = []
    for route in app.routes:
        if not isinstance(route, APIRoute) or not route.path.startswith("/api/v1"):
            continue
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            found.append((method, route.path))
    return found


ROUTES = _routes()


def _concrete(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "1", path)


def test_route_inventory_is_not_empty():
    assert len(ROUTES) > 100


@pytest.mark.parametrize("method,path", [r for r in ROUTES if r not in PUBLIC])
def test_anonymous_request_is_refused(client, method, path):
    # Send a valid CSRF token so the refusal comes from the sign-in check, not the CSRF check.
    token = client.get("/api/v1/auth/csrf").json()["data"]["csrf_token"]
    response = client.request(method, _concrete(path), json={}, headers={"X-CSRF-Token": token})
    assert response.status_code == 401, f"{method} {path} returned {response.status_code}"


def test_public_routes_are_the_documented_ones():
    # If this list changes, the change must be deliberate and documented.
    assert {r for r in ROUTES if r in PUBLIC} == PUBLIC
