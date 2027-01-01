import httpx
import pytest

from app.services.ai import provider as prov
from tests.helpers import get, new_client, patch, post, put, register


@pytest.fixture()
def fake_model(monkeypatch):
    # reply=None means the model answers nothing (unreachable for chat). The status check
    # still succeeds unless the test sets state["down"], so "connected" can be tested on its own.
    state = {"reply": None, "calls": 0, "down": False}

    def handle(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        if request.url.path == "/api/tags":
            if state["down"]:
                raise httpx.ConnectError("refused", request=request)
            return httpx.Response(200, json={"models": [{"name": "llama3.1:latest"}]})
        if state["reply"] is None:
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, json={"message": {"content": state["reply"]}})

    monkeypatch.setattr(prov, "_transport", httpx.MockTransport(handle))
    return state


def _founder():
    c = new_client()
    register(c, "founder@example.com")
    return c


def _team():
    """Founder first (the first account is the founder), then a team member."""
    founder = _founder()
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, member


def _task_titles(client):
    data = get(client, "/tasks").json()["data"]
    return [t["title"] for t in data.get("items", data.get("tasks", []))]


# --- settings -------------------------------------------------------------------

def test_settings_show_environment_defaults_and_who_can_edit():
    c = _founder()
    data = get(c, "/ai/settings").json()["data"]
    assert data["source"] == "environment" and data["can_edit"] is True
    assert "ollama" in data["providers"] and "openai" not in data["providers"]


def test_founder_can_switch_ai_off_and_back_on(fake_model):
    c = _founder()
    off = put(c, "/ai/settings", {"provider": "none"}).json()["data"]
    assert off["provider"] == "none" and off["source"] == "saved"
    assert get(c, "/ai/status").json()["data"]["state"] == "unavailable"
    on = put(c, "/ai/settings", {"provider": "ollama", "base_url": "http://localhost:11434", "model": "llama3.1", "timeout_seconds": 30}).json()["data"]
    assert on["provider"] == "ollama" and on["timeout_seconds"] == 30
    assert get(c, "/ai/status").json()["data"]["state"] == "connected"


def test_settings_reject_public_addresses_bad_models_and_openai():
    c = _founder()
    assert put(c, "/ai/settings", {"base_url": "https://8.8.8.8:11434"}).status_code == 422
    assert put(c, "/ai/settings", {"base_url": "http://example.com"}).status_code == 422
    assert put(c, "/ai/settings", {"model": "rm -rf /"}).status_code == 422
    assert put(c, "/ai/settings", {"timeout_seconds": 2}).status_code == 422
    assert put(c, "/ai/settings", {"provider": "openai"}).status_code == 422


def test_only_the_founder_can_change_settings():
    _, member = _team()
    assert get(member, "/ai/settings").json()["data"]["can_edit"] is False
    assert put(member, "/ai/settings", {"provider": "none"}).status_code == 403


# --- task assistance ------------------------------------------------------------

def test_task_assist_creates_proposals_not_tasks(fake_model):
    c = _founder()
    fake_model["reply"] = '{"tasks": [{"title": "Draft the pitch", "priority": "high"}, {"title": "Book investor calls", "priority": "urgent"}]}'
    data = post(c, "/ai/assist/tasks", {"goal": "Prepare the seed round"}).json()["data"]
    assert data["status"] == "completed"
    titles = [p["details"]["title"] for p in data["proposals"]]
    assert titles == ["Draft the pitch", "Book investor calls"]
    assert data["proposals"][1]["details"]["priority"] == "medium"  # unknown priority falls back
    assert "Draft the pitch" not in _task_titles(c)


def test_confirming_a_task_suggestion_creates_the_task(fake_model):
    c = _founder()
    fake_model["reply"] = '{"tasks": [{"title": "Write the update email", "priority": "medium"}]}'
    pid = post(c, "/ai/assist/tasks", {"goal": "Tell investors the news"}).json()["data"]["proposals"][0]["id"]
    assert post(c, f"/ai/proposals/{pid}/confirm").json()["data"]["proposal"]["status"] == "confirmed"
    assert "Write the update email" in _task_titles(c)


def test_task_assist_is_refused_without_permission_and_when_model_is_down(fake_model):
    c, member = _team()
    assert post(member, "/ai/assist/tasks", {"goal": "Anything at all"}).status_code == 403
    data = post(c, "/ai/assist/tasks", {"goal": "Anything at all"}).json()["data"]
    assert data["status"] == "unavailable" and "not reachable" in data["reason"]


# --- calendar assistance --------------------------------------------------------

def test_calendar_assist_proposes_an_event_built_from_the_request(fake_model):
    c = _founder()
    fake_model["reply"] = '{"title": "Investor call with Meera", "starts_at": "2027-01-15T10:00", "ends_at": "2027-01-15T11:00"}'
    data = post(c, "/ai/assist/calendar", {"request": "Call with Meera on 15 January 2027 at 10:00 for one hour"}).json()["data"]
    assert data["status"] == "completed"
    proposal = data["proposals"][0]
    assert proposal["action"] == "calendar.create_event" and proposal["status"] == "pending"
    assert proposal["details"]["starts_at"] == "2027-01-15T10:00"
    confirmed = post(c, f"/ai/proposals/{proposal['id']}/confirm").json()["data"]["proposal"]
    assert confirmed["status"] == "confirmed" and confirmed["result"].startswith("event:")


def test_calendar_assist_refuses_a_time_the_request_did_not_give(fake_model):
    c = _founder()
    fake_model["reply"] = '{"title": "Call", "starts_at": "2027-01-15T09:00", "ends_at": "2027-01-15T10:00"}'
    data = post(c, "/ai/assist/calendar", {"request": "Call on 15 January 2027 at 10:00"}).json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_calendar_assist_asks_for_a_start_when_missing(fake_model):
    c = _founder()
    fake_model["reply"] = '{"missing": "start"}'
    data = post(c, "/ai/assist/calendar", {"request": "Lunch with Ravi soon"}).json()["data"]
    assert data["code"] == "missing_start"


def test_calendar_assist_is_refused_for_team_members(fake_model):
    _, member = _team()
    assert post(member, "/ai/assist/calendar", {"request": "Call at 10:00 on 2027-01-15"}).status_code == 403


# --- research summary -----------------------------------------------------------

def _report_with_source(client, notes):
    r = post(client, "/research", {"title": "Pricing", "query": "competitor pricing", "category": "market", "depth": "quick", "source_count": 3, "report_format": "brief"})
    assert r.status_code == 201, r.text
    rid = r.json()["data"]["report"]["id"]
    s = post(client, f"/research/{rid}/sources", {"title": "Pricing review", "url": "https://example.com/pricing", "publisher": "Example", "published_on": "2026-01-02", "notes": notes})
    assert s.status_code == 201, s.text
    return rid


def test_research_summary_uses_only_the_users_sources(fake_model):
    c = _founder()
    rid = _report_with_source(c, "Competitor raised prices by 12 percent")
    fake_model["reply"] = '{"text": "One competitor raised prices by 12 percent."}'
    data = post(c, f"/ai/research/{rid}/summary").json()["data"]
    assert data["status"] == "completed" and "12" in data["data"]


def test_research_summary_refuses_an_invented_figure(fake_model):
    c = _founder()
    rid = _report_with_source(c, "Competitor raised prices by 12 percent")
    fake_model["reply"] = '{"text": "Prices rose 40 percent."}'
    data = post(c, f"/ai/research/{rid}/summary").json()["data"]
    assert data["status"] == "unavailable" and data["code"] == "invalid_output"


def test_research_summary_needs_some_text_first(fake_model):
    c = _founder()
    r = post(c, "/research", {"title": "Empty", "query": "q", "category": "market", "depth": "quick", "source_count": 3, "report_format": "brief"})
    rid = r.json()["data"]["report"]["id"]
    data = post(c, f"/ai/research/{rid}/summary").json()["data"]
    assert data["code"] == "no_source" and fake_model["calls"] == 0
