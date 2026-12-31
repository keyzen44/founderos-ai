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
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3.1:latest"}]})
        return httpx.Response(200, json={"message": {"content": state["reply"]}})

    monkeypatch.setattr(prov, "_transport", httpx.MockTransport(handle))
    return state


def _founder_with_meeting(notes=""):
    c = new_client()
    register(c, "founder@example.com")
    r = post(c, "/meetings", {"title": "Board prep", "notes": notes})
    assert r.status_code == 201, r.text
    return c, r.json()["data"]["meeting"]["id"]


def test_no_notes_means_no_model_call(fake_model):
    c, mid = _founder_with_meeting(notes="")
    data = post(c, f"/meetings/{mid}/summary/extract").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "no_source"
    assert fake_model["calls"] == 0


def test_extraction_returns_a_draft_and_saves_nothing(fake_model):
    c, mid = _founder_with_meeting(notes="We agreed to pilot in May. Ravi to send the pricing sheet by Friday.")
    fake_model["reply"] = (
        '{"summary": "Pilot agreed for May.", "decisions": ["Pilot in May"], '
        '"action_items": [{"title": "Send pricing sheet", "owner": "Ravi", "due": "Friday"}, {"title": "", "owner": "x", "due": ""}]}'
    )
    data = post(c, f"/meetings/{mid}/summary/extract").json()["data"]
    assert data["status"] == "completed"
    assert data["data"]["summary"] == "Pilot agreed for May."
    assert data["data"]["action_items"] == [{"title": "Send pricing sheet", "owner": "Ravi", "due": "Friday"}]
    detail = get(c, f"/meetings/{mid}").json()["data"]["meeting"]
    assert detail["action_items"] == []


def test_model_down_is_reported_honestly(fake_model):
    c, mid = _founder_with_meeting(notes="Some notes")
    data = post(c, f"/meetings/{mid}/summary/extract").json()["data"]
    assert data["status"] == "unavailable"
    assert "not reachable" in data["reason"]


def test_malformed_model_output_is_not_saved(fake_model):
    c, mid = _founder_with_meeting(notes="Some notes")
    fake_model["reply"] = '{"summary": 42, "action_items": "none"}'
    data = post(c, f"/meetings/{mid}/summary/extract").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_extraction_is_bounded(fake_model):
    from app.services.ai.meetings import MAX_ACTIONS, MAX_DECISIONS, validate_extraction

    raw = {"summary": "x" * 5000, "decisions": ["d"] * 50, "action_items": [{"title": f"t{i}"} for i in range(40)]}
    out = validate_extraction(raw)
    assert len(out["summary"]) == 1000
    assert len(out["decisions"]) == MAX_DECISIONS
    assert len(out["action_items"]) == MAX_ACTIONS


def test_null_and_empty_fields_from_the_model_are_accepted(fake_model):
    """Real models often return null for an unknown owner or date, or omit a list. That is not invalid output."""
    from app.services.ai.meetings import validate_extraction

    out = validate_extraction({
        "summary": "Agreed to move the launch to March.",
        "decisions": None,
        "action_items": [{"title": "Send the revised plan", "owner": None, "due": None}, {"title": "Book room", "owner": "Priya"}],
    })
    assert out["summary"].startswith("Agreed")
    assert out["decisions"] == []
    assert out["action_items"][0] == {"title": "Send the revised plan", "owner": "", "due": ""}
    assert out["action_items"][1]["owner"] == "Priya"
