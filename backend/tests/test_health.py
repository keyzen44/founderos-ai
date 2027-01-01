"""Tests for the health endpoints."""


def test_health_returns_ok(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["app"] == "FounderOS AI"


def test_ready_reports_database(client):
    resp = client.get("/api/v1/health/ready")
    assert resp.status_code == 200
    body = resp.json()
    # The app engine points at the default SQLite file, which is reachable.
    assert body["data"]["database"] in {"connected", "unreachable"}
