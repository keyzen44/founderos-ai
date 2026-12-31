import datetime as dt

from app.database import SessionLocal
from app.models.ai import AIProposal
from tests.helpers import get, new_client, post, register


def _founder():
    c = new_client()
    register(c, "founder@example.com")
    return c


def _task_titles(client):
    data = get(client, "/tasks").json()["data"]
    items = data.get("items", data.get("tasks", []))
    return [t["title"] for t in items]


def test_context_requires_sign_in():
    assert get(new_client(), "/ai/context").status_code == 401


def test_proposal_does_not_run_until_confirmed():
    c = _founder()
    r = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Call the bank"}})
    assert r.status_code == 201, r.text
    proposal = r.json()["data"]["proposal"]
    assert proposal["status"] == "pending" and proposal["label"] == "Create a task"
    assert "Call the bank" not in _task_titles(c)


def test_confirm_runs_the_action_once_and_records_the_result():
    c = _founder()
    pid = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Send the deck"}}).json()["data"]["proposal"]["id"]
    r = post(c, f"/ai/proposals/{pid}/confirm")
    assert r.status_code == 200, r.text
    done = r.json()["data"]["proposal"]
    assert done["status"] == "confirmed" and done["result"].startswith("task:")
    assert "Send the deck" in _task_titles(c)
    again = post(c, f"/ai/proposals/{pid}/confirm")
    assert again.status_code == 422


def test_rejected_proposal_never_runs():
    c = _founder()
    pid = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Never created"}}).json()["data"]["proposal"]["id"]
    assert post(c, f"/ai/proposals/{pid}/reject").json()["data"]["proposal"]["status"] == "rejected"
    assert post(c, f"/ai/proposals/{pid}/confirm").status_code == 422
    assert "Never created" not in _task_titles(c)


def test_unknown_action_is_refused():
    c = _founder()
    r = post(c, "/ai/proposals", {"action": "payments.send", "payload": {}})
    assert r.status_code == 422


def test_payload_is_validated_before_it_is_stored():
    c = _founder()
    r = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "", "unexpected": True}})
    assert r.status_code == 422


def test_team_member_cannot_propose_task_creation():
    founder = _founder()
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    assert post(member, "/ai/proposals", {"action": "task.create", "payload": {"title": "x"}}).status_code == 403


def test_other_users_cannot_confirm_my_proposal():
    founder = _founder()
    pid = post(founder, "/ai/proposals", {"action": "task.create", "payload": {"title": "Private"}}).json()["data"]["proposal"]["id"]
    other = new_client()
    register(other, "other@example.com", name="Other Person")
    assert post(other, f"/ai/proposals/{pid}/confirm").status_code == 404


def test_expired_proposal_is_refused_and_closed():
    c = _founder()
    pid = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Too old"}}).json()["data"]["proposal"]["id"]
    db = SessionLocal()
    try:
        row = db.get(AIProposal, pid)
        row.created_at = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=25)
        db.commit()
    finally:
        db.close()
    assert post(c, f"/ai/proposals/{pid}/confirm").status_code == 422
    assert "Too old" not in _task_titles(c)


def test_context_is_bounded_and_respects_roles():
    c = _founder()
    for i in range(25):
        post(c, "/tasks", {"title": f"Bulk task {i}"})
    data = get(c, "/ai/context?sources=tasks").json()["data"]
    assert len(data["sources"]["tasks"]) <= data["limit_per_source"] == 20
    assert data["skipped"] == []
    sid = post(c, "/stakeholders", {"name": "Confidential Partner"}).json()["data"]["stakeholder"]["id"]
    assert post(c, f"/stakeholders/{sid}/requests", {"title": "Secret founder request"}).status_code == 201
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    mdata = get(member, "/ai/context?sources=tasks,stakeholder_requests").json()["data"]
    titles = [r["title"] for r in mdata["sources"].get("stakeholder_requests", [])]
    assert "Secret founder request" not in titles
    assert "Bulk task 0" not in [t["title"] for t in mdata["sources"].get("tasks", [])]


def test_unknown_sources_are_ignored_not_queried():
    c = _founder()
    data = get(c, "/ai/context?sources=users,tasks").json()["data"]
    assert set(data["sources"]) == {"tasks"}
