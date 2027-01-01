import httpx
import pytest

from app.database import SessionLocal
from app.models.ai import AIActionLog
from app.services.ai import provider as prov
from app.services.ai import service as svc
from tests.helpers import get, new_client, register


@pytest.fixture()
def mock_ollama(monkeypatch):
    """Route provider calls to a fake Ollama. Tests set `handler` to shape each reply."""
    state = {"handler": None}

    def handle(request: httpx.Request) -> httpx.Response:
        return state["handler"](request)

    monkeypatch.setattr(prov, "_transport", httpx.MockTransport(handle))
    return state


def _tags(*names):
    return lambda req: httpx.Response(200, json={"models": [{"name": n} for n in names]})


def test_status_requires_sign_in():
    assert get(new_client(), "/ai/status").status_code == 401


def test_status_reports_unreachable_ollama_and_never_leaks_keys():
    client = new_client()
    register(client, "founder@example.com")
    data = get(client, "/ai/status").json()["data"]
    assert data["provider"] == "ollama"
    assert data["state"] == "unavailable"
    assert "not reachable" in data["reason"]
    assert "api_key" not in str(data).lower()
    assert len(data["setup_steps"]) >= 4


def test_status_connected_when_model_installed(mock_ollama):
    mock_ollama["handler"] = _tags("llama3.1:latest")
    data = prov.OllamaProvider("llama3.1", 5).check()
    assert data["state"] == "connected" and data["model_installed"] is True


def test_status_explains_missing_model(mock_ollama):
    mock_ollama["handler"] = _tags("mistral:7b")
    data = prov.OllamaProvider("llama3.1", 5).check()
    assert data["state"] == "unavailable" and "not installed" in data["reason"]


def test_chat_json_returns_parsed_object(mock_ollama):
    mock_ollama["handler"] = lambda req: httpx.Response(200, json={"message": {"content": '{"summary": "Two actions."}'}})
    assert prov.OllamaProvider("llama3.1", 5).chat_json("sys", "user") == {"summary": "Two actions."}


def test_invalid_json_is_rejected_not_shown(mock_ollama):
    mock_ollama["handler"] = lambda req: httpx.Response(200, json={"message": {"content": "not json at all"}})
    with pytest.raises(prov.AIUnavailable) as exc:
        prov.OllamaProvider("llama3.1", 5).chat_json("sys", "user")
    assert exc.value.code == "invalid_output"


def test_timeout_is_reported_with_its_own_code(mock_ollama):
    def slow(req):
        raise httpx.ReadTimeout("slow", request=req)

    mock_ollama["handler"] = slow
    with pytest.raises(prov.AIUnavailable) as exc:
        prov.OllamaProvider("llama3.1", 1).chat_json("sys", "user")
    assert exc.value.code == "timeout"


def test_validator_failure_saves_nothing(mock_ollama):
    mock_ollama["handler"] = lambda req: httpx.Response(200, json={"message": {"content": '{"unexpected": 1}'}})

    def validate(raw):
        return {"summary": str(raw["summary"])}

    with pytest.raises(prov.AIUnavailable) as exc:
        prov.run_structured(prov.OllamaProvider("llama3.1", 5), "s", "u", validate)
    assert exc.value.code == "invalid_output"


def test_actions_are_logged_without_prompt_text(mock_ollama):
    db = SessionLocal()
    try:
        mock_ollama["handler"] = lambda req: httpx.Response(200, json={"message": {"content": '{"ok": true}'}})
        done = svc.run_action(db, None, "test.action", "SECRET SYSTEM PROMPT", "PRIVATE USER TEXT", lambda raw: raw, provider=prov.OllamaProvider("llama3.1", 5))
        assert done["status"] == "completed" and done["data"] == {"ok": True}
        mock_ollama["handler"] = lambda req: httpx.Response(500)
        failed = svc.run_action(db, None, "test.action", "s", "PRIVATE USER TEXT", lambda raw: raw, provider=prov.OllamaProvider("llama3.1", 5))
        assert failed["status"] == "unavailable"
        rows = db.query(AIActionLog).all()
        assert [r.status for r in rows] == ["completed", "unavailable"]
        assert all("PRIVATE" not in (r.reason or "") and "SECRET" not in (r.reason or "") for r in rows)
    finally:
        db.close()


def test_ai_off_and_unbuilt_providers_say_so():
    assert prov.NoProvider().check()["state"] == "unavailable"
    assert "not built yet" in prov.NotYetSupported("openai").check()["reason"]
    with pytest.raises(prov.AIUnavailable):
        prov.NoProvider().chat_json("s", "u")


def test_rest_of_app_works_while_ai_is_down():
    client = new_client()
    register(client, "founder@example.com")
    assert get(client, "/ai/status").json()["data"]["state"] == "unavailable"
    assert get(client, "/tasks").status_code == 200
    assert get(client, "/dashboard").status_code == 200
