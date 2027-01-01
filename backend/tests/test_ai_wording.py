import httpx
import pytest

from app.services.ai import provider as prov
from app.services.communications.templates import required_fields
from tests.helpers import get, new_client, patch, post, register


@pytest.fixture()
def fake_model(monkeypatch):
    state = {"reply": None, "calls": 0}

    def handle(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        if state["reply"] is None:
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, json={"message": {"content": state["reply"]}})

    monkeypatch.setattr(prov, "_transport", httpx.MockTransport(handle))
    return state


def _create(client, body=None):
    fields = {k: "x" for k in required_fields("follow_up")}
    r = post(client, "/emails", {"kind": "follow_up", "tone": "formal", "recipient": "buyer@example.com", "fields": fields})
    assert r.status_code == 201, r.text
    draft = r.json()["data"]["draft"]
    if body is not None:
        assert patch(client, f"/emails/{draft['id']}", {"body": body}).status_code == 200
    return draft["id"]


_draft = _create


def _founder():
    c = new_client()
    register(c, "founder@example.com")
    return c


def test_proofread_returns_a_suggestion_and_leaves_the_draft_alone(fake_model):
    c = _founder()
    body = "Hi there, the invoice is 250000 rupees, due 31 Dec. Thanks"
    did = _draft(c, body)
    fake_model["reply"] = '{"text": "Hi there, the invoice is 250000 rupees, due 31 Dec. Thanks."}'
    data = post(c, f"/emails/{did}/ai/proofread").json()["data"]
    assert data["status"] == "completed"
    assert data["data"]["suggestion"].endswith("Thanks.")
    assert data["data"]["note"].startswith("Suggestion only")
    assert get(c, f"/emails/{did}").json()["data"]["draft"]["body"] == body


def test_dropped_figure_is_rejected(fake_model):
    c = _founder()
    did = _draft(c, "The fee is 250000 rupees.")
    fake_model["reply"] = '{"text": "The fee is a large amount."}'
    data = post(c, f"/emails/{did}/ai/rewrite").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_invented_figure_is_rejected(fake_model):
    c = _founder()
    did = _draft(c, "We can meet on Monday.")
    fake_model["reply"] = '{"text": "We can meet on Monday at 10:30 with 3 partners."}'
    data = post(c, f"/emails/{did}/ai/improve_tone").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_no_model_means_honest_unavailable(fake_model):
    c = _founder()
    did = _draft(c, "Please confirm the date.")
    data = post(c, f"/emails/{did}/ai/grammar").json()["data"]
    assert data["status"] == "unavailable" and "not reachable" in data["reason"]


def test_empty_draft_is_not_sent_to_the_model(fake_model):
    c = _founder()
    did = _create(c)
    cleared = patch(c, f"/emails/{did}", {"body": ""})
    assert cleared.status_code == 200, cleared.text
    data = post(c, f"/emails/{did}/ai/summarize").json()["data"]
    assert data["code"] == "no_source"
    assert fake_model["calls"] == 0


def test_unknown_action_is_refused():
    c = _founder()
    did = _draft(c, "Hello")
    assert post(c, f"/emails/{did}/ai/send_now").status_code == 422
