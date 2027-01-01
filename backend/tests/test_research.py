import io

from docx import Document as DocxDocument

from app.config import settings
from tests.helpers import get, new_client, patch, post, register, request


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, member


def _report(client, **overrides):
    body = {"query": "EU payments market size", "category": "market", "depth": "standard", "source_count": 5, "report_format": "report", **overrides}
    r = post(client, "/research", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["report"]


def test_seven_categories_are_listed():
    founder, _ = _team()
    assert len(get(founder, "/research/catalogue").json()["data"]["categories"]) == 7


def test_invalid_choices_are_rejected():
    founder, _ = _team()
    assert post(founder, "/research", {"category": "astrology"}).status_code == 422
    assert post(founder, "/research", {"depth": "forever"}).status_code == 422
    assert post(founder, "/research", {"source_count": 0}).status_code == 422
    assert post(founder, "/research", {"source_count": 51}).status_code == 422


def test_team_member_cannot_use_research():
    _, member = _team()
    assert get(member, "/research").status_code == 403
    assert post(member, "/research", {}).status_code == 403


def test_run_is_honestly_unavailable_and_creates_no_sources():
    founder, _ = _team()
    rep = _report(founder)
    r = post(founder, f"/research/{rep['id']}/run")
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["run"]["status"] == "unavailable"
    assert "not configured" in data["run"]["reason"]
    assert data["report"]["sources"] == []
    assert len(data["report"]["runs"]) == 1


def test_provider_states_are_all_honest(monkeypatch):
    founder, _ = _team()
    rep = _report(founder)
    monkeypatch.setattr(settings, "research_provider", "tavily")
    monkeypatch.setattr(settings, "tavily_api_key", "")
    data = post(founder, f"/research/{rep['id']}/run").json()["data"]
    assert data["run"]["status"] == "unavailable" and "API key is not set" in data["run"]["reason"]
    monkeypatch.setattr(settings, "tavily_api_key", "test-key")
    data = post(founder, f"/research/{rep['id']}/run").json()["data"]
    assert data["run"]["status"] == "unavailable" and "not built yet" in data["run"]["reason"]
    assert data["report"]["live_research"] == "unavailable"
    assert data["report"]["sources"] == []


def test_sources_need_real_web_links():
    founder, _ = _team()
    rep = _report(founder)
    base = f"/research/{rep['id']}/sources"
    assert post(founder, base, {"title": "x", "url": "javascript:alert(1)"}).status_code == 422
    assert post(founder, base, {"title": "x", "url": "ftp://files.example.com/a"}).status_code == 422
    assert post(founder, base, {"title": "x", "url": "not a link"}).status_code == 422
    ok = post(founder, base, {"title": "Payments report", "url": "https://example.com/report", "publisher": "Example", "published_on": "2026-05-01"})
    assert ok.status_code == 201, ok.text
    src = ok.json()["data"]["report"]["sources"][0]
    assert src["verification"] == "unverified"


def test_bad_published_date_is_rejected():
    founder, _ = _team()
    rep = _report(founder)
    assert post(founder, f"/research/{rep['id']}/sources", {"url": "https://example.com", "published_on": "May 2026"}).status_code == 422


def test_verification_status_is_recorded_by_user():
    founder, _ = _team()
    rep = _report(founder)
    post(founder, f"/research/{rep['id']}/sources", {"title": "A", "url": "https://example.com/a"})
    sid = get(founder, f"/research/{rep['id']}").json()["data"]["report"]["sources"][0]["id"]
    r = patch(founder, f"/research/{rep['id']}/sources/{sid}", {"verification": "checked"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["report"]["verified_count"] == 1
    assert patch(founder, f"/research/{rep['id']}/sources/{sid}", {"verification": "trusted"}).status_code == 422


def test_body_edit_and_delete_source():
    founder, _ = _team()
    rep = _report(founder)
    body = patch(founder, f"/research/{rep['id']}", {"body": "# Findings\n\n- Market is growing."}).json()["data"]["report"]
    assert body["body"].startswith("# Findings")
    post(founder, f"/research/{rep['id']}/sources", {"title": "A", "url": "https://example.com/a"})
    sid = get(founder, f"/research/{rep['id']}").json()["data"]["report"]["sources"][0]["id"]
    assert request(founder, "DELETE", f"/research/{rep['id']}/sources/{sid}").status_code == 200


def test_export_contains_only_user_entered_sources():
    founder, _ = _team()
    rep = _report(founder, title="EU payments")
    empty = founder.get(f"/api/v1/research/{rep['id']}/export?format=docx")
    assert empty.status_code == 200
    assert b"No sources have been added yet" in empty.content or empty.content[:2] == b"PK"
    post(founder, f"/research/{rep['id']}/sources", {"title": "Central bank note", "url": "https://example.com/cb", "publisher": "Central bank"})
    docx = founder.get(f"/api/v1/research/{rep['id']}/export?format=docx")
    text = "\n".join(p.text for p in DocxDocument(io.BytesIO(docx.content)).paragraphs)
    assert "Sources" in text and "Central bank note" in text and "https://example.com/cb" in text
    pdf = founder.get(f"/api/v1/research/{rep['id']}/export?format=pdf")
    assert pdf.content[:5] == b"%PDF-"
    assert founder.get(f"/api/v1/research/{rep['id']}/export?format=odt").status_code == 422


def test_delete_report_hides_it():
    founder, _ = _team()
    rep = _report(founder)
    assert request(founder, "DELETE", f"/research/{rep['id']}").status_code == 200
    assert get(founder, f"/research/{rep['id']}").status_code == 404
