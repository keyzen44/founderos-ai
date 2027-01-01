import io

from openpyxl import load_workbook

from tests.helpers import get, new_client, patch, post, register, request


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Priya Assistant").json()["data"]["user"]["id"]
    patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, ea, member


def _search(client, q, categories=None):
    url = f"/search?q={q}" + (f"&categories={categories}" if categories else "")
    r = get(client, url)
    assert r.status_code in (200, 403), r.text
    return r


def test_query_must_be_two_characters():
    founder, _, _ = _team()
    assert get(founder, "/search?q=a").status_code == 422


def test_founder_finds_records_across_modules_with_paths():
    founder, _, _ = _team()
    post(founder, "/tasks", {"title": "Quarterly zebra review"})
    post(founder, "/documents", {"title": "Zebra policy memo", "content": "Body", "visibility": "private"})
    post(founder, "/stakeholders", {"name": "Zebra Capital"})
    data = _search(founder, "zebra").json()["data"]
    labels = {g["label"] for g in data["groups"]}
    assert {"Tasks", "Documents", "Stakeholders"} <= labels
    task_hit = next(g for g in data["groups"] if g["category"] == "tasks")["results"][0]
    assert task_hit["path"] == "/app/tasks" and task_hit["title"] == "Quarterly zebra review"
    assert data["total"] >= 3


def test_team_member_sees_team_titles_but_no_private_documents_or_content_matches():
    founder, _, member = _team()
    post(founder, "/documents", {"title": "Salary plan", "content": "secret mango figures", "visibility": "private"})
    post(founder, "/documents", {"title": "Team handbook", "content": "mango welcome", "visibility": "team"})
    titles = lambda d: [h["title"] for g in d["groups"] for h in g["results"]]  # noqa: E731
    by_title = _search(member, "handbook").json()["data"]
    assert "Team handbook" in titles(by_title)
    # Team members search titles only, so a content-only match is not returned.
    assert titles(_search(member, "mango").json()["data"]) == []
    # The private document is invisible even by its own title.
    assert titles(_search(member, "salary").json()["data"]) == []
    # The founder can match content.
    assert "Salary plan" in titles(_search(founder, "mango").json()["data"])


def test_team_member_is_told_which_sources_were_skipped_without_their_contents():
    founder, _, member = _team()
    post(founder, "/stakeholders", {"name": "Hidden Investor"})
    data = _search(member, "hidden").json()["data"]
    assert "Stakeholders" in data["skipped"]
    assert data["total"] == 0


def test_category_filter_limits_results():
    founder, _, _ = _team()
    post(founder, "/tasks", {"title": "Filter quokka task"})
    post(founder, "/documents", {"title": "Quokka doc", "content": "x", "visibility": "private"})
    data = _search(founder, "quokka", "documents").json()["data"]
    assert [g["category"] for g in data["groups"]] == ["documents"]


def test_suggestions_are_short_and_use_the_same_rules():
    founder, _, member = _team()
    post(founder, "/tasks", {"title": "Suggest otter one"})
    s = get(founder, "/search/suggest?q=otter").json()["data"]["suggestions"]
    assert s and s[0]["title"] == "Suggest otter one" and len(s) <= 6
    assert get(member, "/search/suggest?q=otter").json()["data"]["suggestions"] == []


def test_report_types_list_seven():
    founder, _, _ = _team()
    types = get(founder, "/reports/types").json()["data"]["types"]
    assert len(types) == 7


def test_every_report_runs_for_founder_and_has_a_period():
    founder, _, _ = _team()
    post(founder, "/tasks", {"title": "Report task"})
    for t in [x["key"] for x in get(founder, "/reports/types").json()["data"]["types"]]:
        r = get(founder, f"/reports/{t}")
        assert r.status_code == 200, (t, r.text)
        rep = r.json()["data"]["report"]
        assert rep["available"] is True
        assert rep["period"]["from"] <= rep["period"]["to"]
        assert all("value" in c for c in rep["cards"])


def test_task_overview_counts_real_tasks():
    founder, _, _ = _team()
    post(founder, "/tasks", {"title": "Counted task"})
    rep = get(founder, "/reports/task_overview").json()["data"]["report"]
    created = next(c for c in rep["cards"] if c["label"] == "Tasks created")
    assert created["value"] >= 1


def test_bad_inputs_are_rejected():
    founder, _, _ = _team()
    assert get(founder, "/reports/nope").status_code == 422
    assert get(founder, "/reports/task_overview?date_from=2027-02-01&date_to=2027-01-01").status_code == 422
    assert get(founder, "/reports/task_overview?date_from=2020-01-01&date_to=2027-01-01").status_code == 422
    assert get(founder, "/reports/task_overview?date_from=01/02/2027").status_code == 422


def test_team_member_cannot_run_reports():
    _, _, member = _team()
    assert get(member, "/reports/task_overview").status_code == 403


def test_assistant_can_run_reports():
    _, ea, _ = _team()
    assert get(ea, "/reports/meetings_actions").status_code == 200


def test_exports_are_real_files_with_the_same_numbers():
    founder, _, _ = _team()
    post(founder, "/tasks", {"title": "Export task"})
    x = request(founder, "GET", "/reports/task_overview/export?format=xlsx")
    assert x.status_code == 200 and "spreadsheetml" in x.headers["content-type"]
    wb = load_workbook(io.BytesIO(x.content))
    assert wb.sheetnames[0] == "Summary"
    assert wb["Summary"]["A1"].value == "Measure"
    d = request(founder, "GET", "/reports/task_overview/export?format=docx")
    assert d.content[:2] == b"PK"
    p = request(founder, "GET", "/reports/task_overview/export?format=pdf")
    assert p.content[:5] == b"%PDF-"
    assert request(founder, "GET", "/reports/task_overview/export?format=csv").status_code == 422


def test_founder_finds_stakeholder_notes_and_requests():
    founder, _, _ = _team()
    sid = post(founder, "/stakeholders", {"name": "Marlin Partners"}).json()["data"]["stakeholder"]["id"]
    r = post(founder, f"/stakeholders/{sid}/notes", {"body": "Wants a narwhal pilot by June"})
    assert r.status_code == 201, r.text
    r = post(founder, f"/stakeholders/{sid}/requests", {"title": "Narwhal data export", "description": "Quarterly"})
    assert r.status_code == 201, r.text
    data = _search(founder, "narwhal").json()["data"]
    by_cat = {g["category"]: g["results"] for g in data["groups"]}
    assert by_cat["notes"][0]["title"] == "Note on Marlin Partners"
    assert "narwhal" in by_cat["notes"][0]["snippet"].lower()
    assert by_cat["requests"][0]["title"] == "Narwhal data export"
