import datetime as dt

import httpx
import pytest
from sqlalchemy import update

from app.database import SessionLocal
from app.models.ai import AIProposal
from app.services.ai import provider as prov
from tests.helpers import get, new_client, post, register


@pytest.fixture()
def fake_model(monkeypatch):
    state = {"reply": None}

    def handle(request: httpx.Request) -> httpx.Response:
        if state["reply"] is None:
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, json={"message": {"content": state["reply"]}})

    monkeypatch.setattr(prov, "_transport", httpx.MockTransport(handle))
    return state


def _founder():
    c = new_client()
    register(c, "founder@example.com")
    return c


def _history(c):
    r = get(c, "/ai/history")
    assert r.status_code == 200, r.text
    return r.json()["data"]["items"]


def _doc(c):
    r = post(c, "/documents", {"title": "History check", "doc_type": "memo", "content": "Revenue grew 12 percent."})
    return r.json()["data"]["document"]["id"]


def test_empty_history_for_a_new_user():
    assert _history(_founder()) == []


def test_runs_show_outcome_without_prompt_or_output(fake_model):
    c = _founder()
    did = _doc(c)
    fake_model["reply"] = '{"text": "Revenue grew 12 percent in the quarter."}'
    post(c, f"/documents/{did}/ai/rewrite", {"instruction": ""})
    items = _history(c)
    assert len(items) == 1
    item = items[0]
    assert item["kind"] == "run" and item["label"] == "Document help"
    assert item["outcome"] == "Suggestion ready" and item["detail"] == ""
    assert "Revenue" not in str(items)


def test_unavailable_run_shows_the_reason(fake_model):
    c = _founder()
    did = _doc(c)
    post(c, f"/documents/{did}/ai/grammar", {"instruction": ""})
    item = _history(c)[0]
    assert item["outcome"] == "Unavailable" and "not reachable" in item["detail"]


def test_confirmed_suggestion_reports_what_was_created():
    c = _founder()
    pid = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Call the bank"}}).json()["data"]["proposal"]["id"]
    assert post(c, f"/ai/proposals/{pid}/confirm").status_code == 200
    item = next(i for i in _history(c) if i["kind"] == "suggestion")
    assert item["outcome"] == "Done" and item["label"] == "Create a task"
    assert item["detail"].startswith("Task #")


def test_dismissed_suggestion_and_pending_suggestion():
    c = _founder()
    dismissed = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Not now"}}).json()["data"]["proposal"]["id"]
    post(c, f"/ai/proposals/{dismissed}/reject")
    post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Still open"}})
    outcomes = [i["outcome"] for i in _history(c) if i["kind"] == "suggestion"]
    assert sorted(outcomes) == ["Dismissed", "Waiting for you"]


def test_old_pending_suggestion_shows_as_expired():
    c = _founder()
    pid = post(c, "/ai/proposals", {"action": "task.create", "payload": {"title": "Stale"}}).json()["data"]["proposal"]["id"]
    with SessionLocal() as db:
        db.execute(update(AIProposal).where(AIProposal.id == pid).values(created_at=dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=3)))
        db.commit()
    item = next(i for i in _history(c) if i["id"] == f"proposal-{pid}")
    assert item["outcome"] == "Expired"


def test_history_is_private_to_each_user(fake_model):
    founder = _founder()
    did = _doc(founder)
    post(founder, f"/documents/{did}/ai/grammar", {"instruction": ""})
    other = new_client()
    register(other, "other@example.com")
    assert _history(other) == []


def test_automatic_dashboard_briefing_is_not_listed(fake_model):
    from app.services.ai.history import _label_for_run

    assert _label_for_run("dashboard.briefing") is None
    assert _label_for_run("settings.update") is None
    assert _label_for_run("email.grammar") == "Email wording"
