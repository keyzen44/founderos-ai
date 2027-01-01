from app.services.dashboard.service import _conflicting_pairs
from tests.helpers import get, new_client, patch, post, register


def _setup():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    return founder, member, member_id


def test_dashboard_reports_real_counts_and_sections():
    founder, member, member_id = _setup()
    post(founder, "/tasks", {"title": "Late thing", "due_at": "2020-01-02T10:00", "priority": "high"})
    post(founder, "/tasks", {"title": "For Ravi", "assignee_id": member_id, "due_at": "2020-01-03T10:00"})
    post(founder, "/calendar/events", {"title": "Next week sync", "timezone": "Asia/Kolkata", "starts_at": "2030-02-01T09:00", "ends_at": "2030-02-01T10:00"})

    data = get(founder, "/dashboard").json()["data"]
    assert data["timezone"] == "Asia/Kolkata"
    assert data["counts"]["overdue_tasks"] == 2
    assert {t["title"] for t in data["overdue_tasks"]} == {"Late thing", "For Ravi"}
    assert data["pending_approvals"]["count"] == 0  # nothing submitted yet
    assert any(a["kind"] == "overdue" for a in data["attention"])
    assert data["activity"], "recent changes should appear"


def test_team_member_dashboard_only_counts_their_own_tasks():
    founder, member, member_id = _setup()
    post(founder, "/tasks", {"title": "Founder private", "due_at": "2020-01-02T10:00"})
    post(founder, "/tasks", {"title": "Ravi's", "assignee_id": member_id, "due_at": "2020-01-03T10:00"})

    data = get(member, "/dashboard").json()["data"]
    assert data["counts"]["overdue_tasks"] == 1
    assert [t["title"] for t in data["overdue_tasks"]] == ["Ravi's"]
    assert all(a["title"] != "Founder private" for a in data["activity"])


def test_briefing_shows_facts_even_when_the_model_is_down():
    founder, _, _ = _setup()
    data = get(founder, "/dashboard/briefing").json()["data"]
    assert data["status"] == "facts_only"
    assert data["narrative"] is None
    assert any("open task" in f for f in data["facts"])
    assert "not reachable" in data["reason"]


def test_dashboard_requires_sign_in():
    assert get(new_client(), "/dashboard").status_code == 401


def test_conflicting_pairs_finds_only_true_overlaps():
    events = [
        {"title": "A", "occurrence_start": "2027-01-10T09:00", "occurrence_end": "2027-01-10T10:00"},
        {"title": "B", "occurrence_start": "2027-01-10T09:30", "occurrence_end": "2027-01-10T10:30"},
        {"title": "C", "occurrence_start": "2027-01-10T10:30", "occurrence_end": "2027-01-10T11:00"},
    ]
    pairs = _conflicting_pairs(events)
    assert [(p["first"], p["second"]) for p in pairs] == [("A", "B")]  # B ends exactly when C starts: not an overlap
