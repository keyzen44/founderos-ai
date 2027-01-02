import httpx
import pytest

from app.services.ai import provider as prov
from tests.helpers import get, new_client, post, register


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


def _founder():
    c = new_client()
    register(c, "founder@example.com")
    return c


def _doc(client, content):
    r = post(client, "/documents", {"title": "Board update Q1", "doc_type": "board_update", "content": content})
    assert r.status_code == 201, r.text
    return r.json()["data"]["document"]["id"]


def _assist(client, doc_id, action, instruction=""):
    return post(client, f"/documents/{doc_id}/ai/{action}", {"instruction": instruction})


def test_rewrite_returns_a_suggestion_and_leaves_the_document_alone(fake_model):
    c = _founder()
    content = "# Summary\n\nRevenue grew 12 percent to 250000 rupees."
    did = _doc(c, content)
    fake_model["reply"] = '{"text": "# Summary\\n\\nRevenue grew 12 percent to 250000 rupees in the quarter."}'
    data = _assist(c, did, "rewrite").json()["data"]
    assert data["status"] == "completed"
    assert data["data"]["suggestion"].startswith("# Summary")
    assert data["data"]["note"].startswith("Suggestion only")
    assert get(c, f"/documents/{did}").json()["data"]["document"]["content"] == content


def test_dropped_figure_is_rejected(fake_model):
    c = _founder()
    did = _doc(c, "Revenue grew 12 percent.")
    fake_model["reply"] = '{"text": "Revenue grew strongly."}'
    data = _assist(c, did, "grammar").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_draft_with_an_invented_figure_is_rejected(fake_model):
    c = _founder()
    did = _doc(c, "# Summary\n\nRevenue grew.")
    fake_model["reply"] = '{"text": "Headcount reached 42 people."}'
    data = _assist(c, did, "draft", "Say how many people we employ").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_draft_needs_an_instruction_and_never_calls_the_model(fake_model):
    c = _founder()
    did = _doc(c, "# Summary\n\nRevenue grew.")
    data = _assist(c, did, "draft", "   ").json()["data"]
    assert data["code"] == "no_instruction"
    assert fake_model["calls"] == 0


def test_empty_document_is_not_sent_to_the_model(fake_model):
    c = _founder()
    did = _doc(c, "")
    data = _assist(c, did, "summarize").json()["data"]
    assert data["code"] == "no_source"
    assert fake_model["calls"] == 0


def test_no_model_means_honest_unavailable(fake_model):
    c = _founder()
    did = _doc(c, "# Summary\n\nRevenue grew.")
    data = _assist(c, did, "rewrite").json()["data"]
    assert data["status"] == "unavailable" and "not reachable" in data["reason"]


def test_unknown_action_is_refused():
    c = _founder()
    did = _doc(c, "# Summary")
    assert _assist(c, did, "publish_now").status_code == 422


def test_team_member_cannot_use_assist_on_a_document(fake_model):
    founder = _founder()
    did = _doc(founder, "# Summary\n\nRevenue grew.")
    member = new_client()
    register(member, "member@example.com")
    r = _assist(member, did, "rewrite")
    assert r.status_code in (403, 404)
    assert fake_model["calls"] == 0
