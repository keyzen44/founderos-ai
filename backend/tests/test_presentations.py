import io
import zipfile

from pptx import Presentation as PptxDeck

from tests.helpers import get, new_client, patch, post, register, request


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, member


def _deck(client, title="Board update", theme="ink"):
    r = post(client, "/presentations", {"title": title, "subtitle": "Q1 2027", "theme": theme})
    assert r.status_code == 201, r.text
    return r.json()["data"]["presentation"]


def _slide(client, deck_id, body, status=201):
    r = post(client, f"/presentations/{deck_id}/slides", body)
    assert r.status_code == status, r.text
    return r.json()["data"]["presentation"]


def test_six_slide_kinds_and_three_themes_are_listed():
    founder, _ = _team()
    cat = get(founder, "/presentations/catalogue").json()["data"]
    assert [k["key"] for k in cat["kinds"]] == ["title", "agenda", "content", "findings", "recommendations", "conclusion", "table", "chart"]
    assert len(cat["themes"]) == 3


def test_new_deck_starts_with_a_title_slide():
    founder, _ = _team()
    deck = _deck(founder)
    assert deck["slide_count"] == 1
    assert deck["slides"][0]["kind"] == "title"
    assert deck["slides"][0]["title"] == "Board update"


def test_team_member_cannot_build_decks():
    _, member = _team()
    assert get(member, "/presentations").status_code == 403
    assert post(member, "/presentations", {"title": "x"}).status_code == 403


def test_bullets_table_and_chart_are_validated():
    founder, _ = _team()
    deck = _deck(founder)
    too_many = [f"point {i}" for i in range(13)]
    assert post(founder, f"/presentations/{deck['id']}/slides", {"kind": "findings", "bullets": too_many}).status_code == 422
    assert post(founder, f"/presentations/{deck['id']}/slides", {"kind": "table", "table": {"headers": ["A", "B"], "rows": [["1"]]}}).status_code == 422
    assert post(founder, f"/presentations/{deck['id']}/slides", {"kind": "chart", "chart": {"title": "C", "labels": ["x", "y"], "values": ["one", 2]}}).status_code == 422
    assert post(founder, f"/presentations/{deck['id']}/slides", {"kind": "chart", "chart": {"title": "C", "labels": ["x"], "values": [1, 2]}}).status_code == 422
    assert post(founder, f"/presentations/{deck['id']}/slides", {"kind": "lecture"}).status_code == 422


def test_agenda_is_built_from_the_user_slide_titles_not_invented():
    founder, _ = _team()
    deck = _deck(founder)
    _slide(founder, deck["id"], {"kind": "agenda", "title": "Agenda"})
    _slide(founder, deck["id"], {"kind": "findings", "title": "Pipeline is growing", "bullets": ["Two term sheets"]})
    d = _slide(founder, deck["id"], {"kind": "recommendations", "title": "Hire a seller", "bullets": ["Start in May"]})
    agenda = next(s for s in d["slides"] if s["kind"] == "agenda")
    assert agenda["bullets"] == ["Pipeline is growing", "Hire a seller"]


def test_empty_parts_are_flagged_in_preview():
    founder, _ = _team()
    deck = _deck(founder)
    d = _slide(founder, deck["id"], {"kind": "chart", "title": "Spend"})
    chart = d["slides"][-1]
    assert any("No chart data" in w for w in chart["warnings"])
    d = _slide(founder, deck["id"], {"kind": "content", "title": "Blank"})
    assert any("no text" in w for w in d["slides"][-1]["warnings"])


def test_reorder_and_delete_slides_keep_positions_consistent():
    founder, _ = _team()
    deck = _deck(founder)
    a = _slide(founder, deck["id"], {"kind": "content", "title": "A"})["slides"][-1]
    b = _slide(founder, deck["id"], {"kind": "content", "title": "B"})["slides"][-1]
    moved = post(founder, f"/presentations/{deck['id']}/slides/{b['id']}/move", {"direction": "up"}).json()["data"]["presentation"]
    assert [s["title"] for s in moved["slides"]][1:] == ["B", "A"]
    assert [s["position"] for s in moved["slides"]] == [0, 1, 2]
    after = request(founder, "DELETE", f"/presentations/{deck['id']}/slides/{a['id']}").json()["data"]["presentation"]
    assert [s["title"] for s in after["slides"]][1:] == ["B"]


def test_cannot_delete_the_last_slide():
    founder, _ = _team()
    deck = _deck(founder)
    only = deck["slides"][0]["id"]
    assert request(founder, "DELETE", f"/presentations/{deck['id']}/slides/{only}").status_code == 422


def test_pptx_export_has_real_slides_table_and_chart():
    founder, _ = _team()
    deck = _deck(founder, theme="harbour")
    _slide(founder, deck["id"], {"kind": "table", "title": "Pipeline", "table": {"headers": ["Investor", "Stage"], "rows": [["Late Capital", "Intro"]]}})
    _slide(founder, deck["id"], {"kind": "chart", "title": "Spend", "chart": {"title": "Spend", "labels": ["Travel", "Software"], "values": [300, 1000]}})
    _slide(founder, deck["id"], {"kind": "findings", "title": "Findings", "bullets": ["Pipeline grew"]})
    r = request(founder, "GET", f"/presentations/{deck['id']}/export")
    assert r.status_code == 200, r.text
    assert "presentationml" in r.headers["content-type"]
    prs = PptxDeck(io.BytesIO(r.content))
    assert len(prs.slides) == 4
    texts = [sh.text_frame.text for s in prs.slides for sh in s.shapes if sh.has_text_frame]
    assert "Pipeline grew" in " ".join(texts)
    assert any(sh.has_table for s in prs.slides for sh in s.shapes)
    assert any(sh.has_chart for s in prs.slides for sh in s.shapes)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert z.testzip() is None


def test_update_deck_theme_and_delete():
    founder, _ = _team()
    deck = _deck(founder)
    r = patch(founder, f"/presentations/{deck['id']}", {"theme": "mono", "title": "Renamed"})
    assert r.json()["data"]["presentation"]["theme"] == "mono"
    assert patch(founder, f"/presentations/{deck['id']}", {"theme": "neon"}).status_code == 422
    assert request(founder, "DELETE", f"/presentations/{deck['id']}").status_code == 200
    assert get(founder, f"/presentations/{deck['id']}").status_code == 404
