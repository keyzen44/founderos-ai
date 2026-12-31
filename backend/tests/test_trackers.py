import datetime as dt
import io

from openpyxl import Workbook, load_workbook

from app.config import settings
from app.services.trackers.templates import TEMPLATES
from tests.helpers import ensure_csrf, get, new_client, patch, post, register, request


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Priya Assistant").json()["data"]["user"]["id"]
    patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, ea, member


def _tracker(client, template="investor_pipeline", name="Seed pipeline"):
    r = post(client, "/trackers", {"name": name, "template_key": template})
    assert r.status_code == 201, r.text
    return r.json()["data"]["tracker"]


def _row(client, tid, values):
    return post(client, f"/trackers/{tid}/rows", {"values": values})


def _upload(client, path, filename, data, query=""):
    files = {"file": (filename, data, "application/octet-stream")}
    return client.post(f"/api/v1{path}{query}", files=files, headers={"X-CSRF-Token": ensure_csrf(client)})


def _xlsx(rows):
    wb = Workbook()
    ws = wb.active
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_eight_templates_with_unique_column_keys():
    founder, _, _ = _team()
    data = get(founder, "/trackers/catalogue").json()["data"]["templates"]
    assert len(data) == 8 == len(TEMPLATES)
    for t in data:
        keys = [c["key"] for c in t["columns"]]
        assert len(keys) == len(set(keys)), t["key"]


def test_team_member_cannot_use_trackers_but_assistant_can():
    founder, ea, member = _team()
    assert get(member, "/trackers").status_code == 403
    assert post(member, "/trackers", {"name": "x", "template_key": "budget"}).status_code == 403
    assert _tracker(ea, "budget", "EA budget")["name"] == "EA budget"


def test_create_from_template_has_standard_columns():
    founder, _, _ = _team()
    t = _tracker(founder, "project_milestones", "Launch")
    assert [c["key"] for c in t["columns"]][:3] == ["milestone", "owner", "status"]


def test_row_values_are_validated_by_type():
    founder, _, _ = _team()
    t = _tracker(founder, "budget", "Q1 budget")
    assert _row(founder, t["id"], {"category": "Travel", "planned": "lots"}).status_code == 422
    assert _row(founder, t["id"], {"category": "Travel"}).status_code == 422  # planned is required
    assert _row(founder, t["id"], {"category": "Travel", "planned": 500, "nope": 1}).status_code == 422
    assert _row(founder, t["id"], {"category": "Travel", "planned": 500, "status": "maybe"}).status_code == 422
    ok = _row(founder, t["id"], {"category": "Travel", "planned": "1,200.5"})
    assert ok.status_code == 201, ok.text
    assert ok.json()["data"]["row"]["values"]["planned"] == 1200.5


def test_bad_date_is_rejected():
    founder, _, _ = _team()
    t = _tracker(founder, "investor_pipeline")
    r = _row(founder, t["id"], {"investor": "Meera", "stage": "Intro", "status": "waiting", "due_date": "15/01/2027"})
    assert r.status_code == 422


def test_overdue_rows_are_flagged_unless_done():
    founder, _, _ = _team()
    t = _tracker(founder, "investor_pipeline")
    late = _row(founder, t["id"], {"investor": "Late Capital", "stage": "Intro", "status": "waiting", "due_date": "2000-01-01"}).json()["data"]["row"]
    done = _row(founder, t["id"], {"investor": "Done Fund", "stage": "Closed", "status": "done", "due_date": "2000-01-01"}).json()["data"]["row"]
    future = _row(founder, t["id"], {"investor": "Future LP", "stage": "Intro", "status": "waiting", "due_date": "2999-01-01"}).json()["data"]["row"]
    detail = get(founder, f"/trackers/{t['id']}").json()["data"]
    flags = {r["values"]["investor"]: r["overdue"] for r in detail["rows"]}
    assert flags == {"Late Capital": True, "Done Fund": False, "Future LP": False}
    assert detail["summary"]["overdue_count"] == 1
    assert late["id"] and done["id"] and future["id"]


def test_search_filter_sort_and_summary():
    founder, _, _ = _team()
    t = _tracker(founder, "budget", "Plan")
    for cat, planned, actual, status in [("Travel", 300, 120, "done"), ("Software", 1000, 1500, "in_progress"), ("Office", 200, None, "not_started")]:
        _row(founder, t["id"], {"category": cat, "planned": planned, "actual": actual, "status": status})
    base = f"/trackers/{t['id']}"
    assert len(get(founder, base + "?q=soft").json()["data"]["rows"]) == 1
    assert len(get(founder, base + "?filter_key=status&filter_value=done").json()["data"]["rows"]) == 1
    sorted_rows = get(founder, base + "?sort=planned&desc=true").json()["data"]["rows"]
    assert [r["values"]["category"] for r in sorted_rows] == ["Software", "Travel", "Office"]
    summary = get(founder, base + "?chart_by=status").json()["data"]["summary"]
    assert summary["totals"] == {"planned": 1500.0, "actual": 1620.0}
    assert summary["row_count"] == 3
    assert {c["label"]: c["count"] for c in summary["chart"]} == {"done": 1, "in_progress": 1, "not_started": 1}
    assert get(founder, base + "?sort=nope").status_code == 422


def test_update_and_delete_row_keep_history_consistent():
    founder, _, _ = _team()
    t = _tracker(founder, "budget")
    row = _row(founder, t["id"], {"category": "Travel", "planned": 10}).json()["data"]["row"]
    up = patch(founder, f"/trackers/{t['id']}/rows/{row['id']}", {"values": {"actual": 12}})
    assert up.status_code == 200, up.text
    assert up.json()["data"]["row"]["values"]["actual"] == 12
    assert patch(founder, f"/trackers/{t['id']}/rows/{row['id']}", {"values": {"category": None}}).status_code == 422
    assert request(founder, "DELETE", f"/trackers/{t['id']}/rows/{row['id']}").status_code == 200
    assert get(founder, f"/trackers/{t['id']}").json()["data"]["rows"] == []


def test_csv_preview_then_import_infers_types():
    founder, _, _ = _team()
    csv_bytes = b"Name,Amount,Due date,Paid\nRent,1200,2027-02-01,yes\nTravel,, 2027-03-01,no\n"
    r = _upload(founder, "/trackers/preview", "costs.csv", csv_bytes)
    assert r.status_code == 200, r.text
    types = {c["label"]: c["type"] for c in r.json()["data"]["columns"]}
    assert types == {"Name": "text", "Amount": "number", "Due date": "date", "Paid": "checkbox"}
    r = _upload(founder, "/trackers/import", "costs.csv", csv_bytes, "?name=Costs")
    assert r.status_code == 201, r.text
    tid = r.json()["data"]["tracker"]["id"]
    rows = get(founder, f"/trackers/{tid}").json()["data"]["rows"]
    assert rows[0]["values"]["name"] == "Rent"
    assert rows[0]["values"]["paid"] is True and rows[1]["values"]["paid"] is False
    assert "amount" not in rows[1]["values"]  # blank cells are stored as empty, not zero
    assert len(rows) == 2


def test_xlsx_import_reads_dates_and_numbers():
    founder, _, _ = _team()
    data = _xlsx([["Item", "Quantity", "Restock"], ["Cable", 40, dt.date(2027, 4, 2)], ["Adapter", 3, None]])
    r = _upload(founder, "/trackers/import", "stock.xlsx", data, "?name=Stock")
    assert r.status_code == 201, r.text
    cols = {c["key"]: c["type"] for c in r.json()["data"]["tracker"]["columns"]}
    assert cols == {"item": "text", "quantity": "number", "restock": "date"}


def test_upload_rejects_wrong_type_and_oversize():
    founder, _, _ = _team()
    assert _upload(founder, "/trackers/preview", "evil.exe", b"MZ").status_code == 422
    big = b"a,b\n" + b"1,2\n" * (3 * 1024 * 1024)
    assert _upload(founder, "/trackers/preview", "big.csv", big).status_code == 413


def test_export_xlsx_has_headers_rows_and_overdue_highlight():
    founder, _, _ = _team()
    t = _tracker(founder, "investor_pipeline", "Pipeline")
    _row(founder, t["id"], {"investor": "Late Capital", "stage": "Intro", "status": "waiting", "due_date": "2000-01-01"})
    r = request(founder, "GET", f"/trackers/{t['id']}/export")
    assert r.status_code == 200
    assert "spreadsheetml" in r.headers["content-type"]
    ws = load_workbook(io.BytesIO(r.content)).active
    assert ws["A1"].value == "Investor"
    assert ws["A2"].value == "Late Capital"
    assert ws["A2"].fill.fgColor.rgb.endswith("FDE2E1")


def test_delete_hides_tracker():
    founder, _, _ = _team()
    t = _tracker(founder)
    assert request(founder, "DELETE", f"/trackers/{t['id']}").status_code == 200
    assert get(founder, f"/trackers/{t['id']}").status_code == 404
    assert all(i["id"] != t["id"] for i in get(founder, "/trackers").json()["data"]["items"])
