import httpx
import pytest

from app.services.ai import provider as prov
from app.services.ai.briefing import facts_from, make_validator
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


def test_facts_describe_the_real_counts():
    dash = {"counts": {"open_tasks": 3, "overdue_tasks": 1, "due_today": 2, "blocked_tasks": 0, "meetings_today": 0},
            "today_meetings": [], "conflicts_today": [], "attention": [{"kind": "overdue", "message": "1 task(s) are past their deadline."}]}
    facts = facts_from(dash, frozenset({"calendar:read"}))
    assert "3 open task(s), 1 overdue, 2 due today, 0 blocked." in facts
    assert "No meetings today." in facts
    assert "1 task(s) are past their deadline." in facts


def test_calendar_facts_are_left_out_without_calendar_permission():
    dash = {"counts": {"open_tasks": 0, "overdue_tasks": 0, "due_today": 0, "blocked_tasks": 0, "meetings_today": 0},
            "today_meetings": [{"title": "Secret board call", "starts_local": "10:00"}], "conflicts_today": [], "attention": []}
    facts = facts_from(dash, frozenset({"tasks:read_all"}))
    assert not any("Secret board call" in f for f in facts)


def test_narrative_may_restate_facts(fake_model):
    facts = "3 open task(s), 1 overdue."
    fake_model["reply"] = '{"text": "You have 3 open tasks, and 1 is overdue."}'
    out = make_validator(facts)({"text": "You have 3 open tasks, and 1 is overdue."})
    assert "overdue" in out


def test_narrative_with_a_new_figure_is_refused():
    with pytest.raises(ValueError):
        make_validator("3 open task(s).")({"text": "You have 7 open tasks."})


def test_briefing_endpoint_uses_the_model_when_it_answers(fake_model):
    c = _founder()
    post(c, "/tasks", {"title": "Review the deck"})
    facts = get(c, "/dashboard/briefing").json()["data"]["facts"]
    counts_line = next(f for f in facts if "open task" in f)
    n_open = counts_line.split(" ")[0]
    fake_model["reply"] = f'{{"text": "You have {n_open} open task. Start with the deck review."}}'
    data = get(c, "/dashboard/briefing").json()["data"]
    assert data["status"] == "completed"
    assert data["narrative"].startswith("You have")


def test_briefing_refuses_a_narrative_with_invented_figures(fake_model):
    c = _founder()
    fake_model["reply"] = '{"text": "You closed 42 deals this week."}'
    data = get(c, "/dashboard/briefing").json()["data"]
    assert data["status"] == "facts_only"
    assert data["narrative"] is None
    assert data["facts"]
