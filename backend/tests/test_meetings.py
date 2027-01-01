import datetime as dt
import io

from docx import Document
from openpyxl import load_workbook
from sqlalchemy import update

from app.database import SessionLocal
from app.models import Meeting, MeetingActionItem, StakeholderRequest
from tests.helpers import ensure_csrf, error_code, get, new_client, patch, post, register


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Priya Assistant").json()["data"]["user"]["id"]
    patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    return founder, ea, member, member_id


def _meeting(client, **overrides):
    body = {"title": "Board prep", "starts_at": "2027-01-11T10:00", "location": "Office", "attendees": ["ceo@example.com"], "notes": "Discussed hiring plan."}
    body.update(overrides)
    r = post(client, "/meetings", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["meeting"]


def _upload(client, meeting_id, filename, content, content_type="text/plain"):
    token = ensure_csrf(client)
    return client.post(
        f"/api/v1/meetings/{meeting_id}/transcript",
        files={"file": (filename, content, content_type)},
        headers={"X-CSRF-Token": token},
    )


def _approved_item(founder, meeting_id, owner_id, title="Send term sheet"):
    r = post(founder, f"/meetings/{meeting_id}/action-items", {"title": title, "owner_id": owner_id, "due_at": "2027-01-12T17:00", "priority": "high"})
    assert r.status_code == 201, r.text
    item_id = r.json()["data"]["action_item"]["id"]
    r = post(founder, f"/meetings/action-items/{item_id}/approve")
    assert r.status_code == 200, r.text
    return item_id, r.json()["data"]["task"]


# --- records and time ---------------------------------------------------------

def test_meeting_time_is_stored_in_utc_and_shown_in_its_zone():
    founder, *_ = _team()
    m = _meeting(founder)
    assert m["starts_at"] == "2027-01-11T04:30:00+00:00"
    assert m["starts_local"] == "2027-01-11T10:00"
    assert m["timezone"] == "Asia/Kolkata"


def test_invalid_attendee_unknown_event_and_unknown_stakeholder_are_rejected():
    founder, *_ = _team()
    assert post(founder, "/meetings", {"title": "X", "attendees": ["not-an-email"]}).status_code == 422
    assert post(founder, "/meetings", {"title": "X", "calendar_event_id": 999}).status_code == 422
    assert post(founder, "/meetings", {"title": "X", "stakeholder_ids": [999]}).status_code == 422


def test_team_member_cannot_create_or_edit_meetings():
    founder, ea, member, _ = _team()
    assert post(member, "/meetings", {"title": "Sneaky"}).status_code == 403
    m = _meeting(founder)
    assert patch(member, f"/meetings/{m['id']}", {"notes": "changed"}).status_code == 404  # not visible at all


def test_assistant_manages_meetings_but_cannot_approve_actions():
    founder, ea, *_ = _team()
    m = _meeting(ea)
    assert m["notes"] == "Discussed hiring plan."
    item = post(ea, f"/meetings/{m['id']}/action-items", {"title": "Book room"}).json()["data"]["action_item"]
    r = post(ea, f"/meetings/action-items/{item['id']}/approve")
    assert r.status_code == 403
    assert error_code(r) == "PERMISSION_DENIED"


def test_team_member_sees_only_their_approved_actions_and_no_notes():
    founder, ea, member, member_id = _team()
    m = _meeting(founder)
    _approved_item(founder, m["id"], member_id)
    post(founder, f"/meetings/{m['id']}/action-items", {"title": "Founder-only idea"})  # proposed, not visible

    listed = get(member, "/meetings").json()["data"]["items"]
    assert [x["id"] for x in listed] == [m["id"]]
    seen = listed[0]
    assert "notes" not in seen and "transcript_filename" not in seen and "attendees" not in seen
    assert [a["title"] for a in seen["action_items"]] == ["Send term sheet"]


def test_search_matches_title_notes_and_agenda_for_managers_only_title_and_agenda_for_members():
    founder, ea, member, member_id = _team()
    m = _meeting(founder, title="Investor catch-up", notes="Secret valuation talk")
    _approved_item(founder, m["id"], member_id)
    hits = lambda c, q: [x["id"] for x in get(c, f"/meetings?q={q}").json()["data"]["items"]]
    assert hits(founder, "valuation") == [m["id"]]
    assert hits(founder, "Investor") == [m["id"]]
    assert hits(member, "valuation") == []  # notes are not searchable by members
    assert hits(member, "Investor") == [m["id"]]


def test_date_range_filter_uses_the_user_timezone():
    founder, *_ = _team()
    _meeting(founder, title="In range", starts_at="2027-01-11T10:00")
    _meeting(founder, title="Out of range", starts_at="2027-02-11T10:00")
    titles = [x["title"] for x in get(founder, "/meetings?from=2027-01-01&to=2027-01-31").json()["data"]["items"]]
    assert titles == ["In range"]


def test_soft_deleted_meeting_disappears():
    founder, *_ = _team()
    m = _meeting(founder)
    from tests.helpers import request
    assert request(founder, "DELETE", f"/meetings/{m['id']}").status_code == 200
    assert get(founder, f"/meetings/{m['id']}").status_code == 404
    assert get(founder, "/meetings").json()["data"]["items"] == []


# --- transcripts -------------------------------------------------------------

def test_txt_transcript_is_stored_and_summary_is_honestly_unavailable():
    founder, *_ = _team()
    m = _meeting(founder, notes="")
    r = _upload(founder, m["id"], "call.txt", "Speaker 1: We agreed on Q2 hiring.".encode("utf-8"))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["meeting"]["has_transcript"] is True
    assert r.json()["data"]["meeting"]["transcript_filename"] == "call.txt"
    summary = post(founder, f"/meetings/{m['id']}/summary/extract").json()["data"]
    # With a transcript present the model is asked; with no model running the answer is honest and nothing is saved.
    assert summary["status"] == "unavailable" and "not reachable" in summary["reason"]


def test_docx_transcript_text_is_read():
    founder, *_ = _team()
    m = _meeting(founder)
    doc = Document()
    doc.add_paragraph("Ravi will send the deck by Friday.")
    buf = io.BytesIO()
    doc.save(buf)
    r = _upload(founder, m["id"], "minutes.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert r.status_code == 200, r.text
    with SessionLocal() as db:
        assert "Ravi will send the deck" in db.get(Meeting, m["id"]).transcript


def test_transcript_rejects_unsupported_corrupt_empty_and_oversized_files():
    founder, ea, member, _ = _team()
    m = _meeting(founder)
    assert _upload(founder, m["id"], "notes.pdf", b"%PDF-1.4").status_code == 422
    assert _upload(founder, m["id"], "broken.docx", b"not a zip file").status_code == 422
    assert _upload(founder, m["id"], "blank.txt", b"   \n").status_code == 422
    big = b"a" * (10 * 1024 * 1024 + 1)
    r = _upload(founder, m["id"], "huge.txt", big)
    assert r.status_code == 413
    assert error_code(r) == "FILE_TOO_LARGE"
    assert _upload(ea, m["id"], "ok.txt", b"hello").status_code == 200  # assistant may upload
    assert _upload(member, m["id"], "ok.txt", b"hello").status_code == 404  # member cannot see the meeting


# --- agenda ------------------------------------------------------------------

def test_agenda_draft_lists_open_actions_stakeholder_requests_and_proposals():
    founder, _, member, member_id = _team()
    m = _meeting(founder, title="Partner review")
    sh = post(founder, "/stakeholders", {"name": "Meera Iyer", "category": "partner"}).json()["data"]["stakeholder"]
    post(founder, f"/stakeholders/{sh['id']}/requests", {"title": "Share pricing sheet", "direction": "incoming"})
    m_id = m["id"]
    from tests.helpers import request
    request(founder, "PATCH", f"/meetings/{m_id}", {"stakeholder_ids": [sh["id"]]})
    _approved_item(founder, m_id, member_id, title="Draft onboarding deck")
    post(founder, f"/meetings/{m_id}/action-items", {"title": "Confirm venue"})

    draft = post(founder, f"/meetings/{m_id}/agenda/draft").json()["data"]["draft"]
    assert "Review open actions" in draft and "Draft onboarding deck" in draft
    assert "Meera Iyer: Share pricing sheet" in draft
    assert "Confirm venue" in draft
    # Drafting does not save anything.
    assert get(founder, f"/meetings/{m_id}").json()["data"]["meeting"]["agenda"] == ""


def test_team_member_cannot_draft_agenda():
    founder, _, member, member_id = _team()
    m = _meeting(founder)
    _approved_item(founder, m["id"], member_id)
    assert post(member, f"/meetings/{m['id']}/agenda/draft").status_code == 403


# --- action items ------------------------------------------------------------

def test_approving_an_action_creates_a_linked_task_and_cannot_be_repeated():
    founder, ea, member, member_id = _team()
    m = _meeting(founder)
    item_id, task = _approved_item(founder, m["id"], member_id)
    assert task["title"] == "Send term sheet"
    assert task["assignee"]["id"] == member_id
    assert task["due_local"] == "2027-01-12T17:00"
    assert "Board prep" in task["description"]
    assert post(founder, f"/meetings/action-items/{item_id}/approve").status_code == 409
    assert post(founder, f"/meetings/action-items/{item_id}/reject").status_code == 409
    assert patch(founder, f"/meetings/action-items/{item_id}", {"title": "Changed"}).status_code == 409
    # The approved task shows in the team member's own task list.
    assert [t["title"] for t in get(member, "/tasks?view=my").json()["data"]["items"]] == ["Send term sheet"]


def test_rejected_action_never_becomes_a_task():
    founder, ea, *_ = _team()
    m = _meeting(founder)
    item = post(ea, f"/meetings/{m['id']}/action-items", {"title": "Maybe"}).json()["data"]["action_item"]
    assert post(founder, f"/meetings/action-items/{item['id']}/reject").status_code == 200
    assert get(founder, "/tasks").json()["data"]["items"] == []


def test_action_item_owner_must_be_active_member_and_edits_are_limited_to_proposals():
    founder, ea, member, member_id = _team()
    m = _meeting(founder)
    assert post(founder, f"/meetings/{m['id']}/action-items", {"title": "X", "owner_id": 999}).status_code == 422
    item = post(founder, f"/meetings/{m['id']}/action-items", {"title": "Edit me", "owner_id": member_id}).json()["data"]["action_item"]
    r = patch(founder, f"/meetings/action-items/{item['id']}", {"title": "Edited", "priority": "critical"})
    assert r.status_code == 200 and r.json()["data"]["action_item"]["title"] == "Edited"


# --- exports -----------------------------------------------------------------

def test_exports_produce_real_docx_pdf_and_xlsx_files():
    founder, *_ = _team()
    m = _meeting(founder, title="Quarterly review", agenda="1. Numbers")
    assert patch(founder, f"/meetings/{m['id']}", {"summary": "Hire two engineers."}).status_code == 200
    _approved_item(founder, m["id"], None, title="Hire two engineers")
    docx = get(founder, f"/meetings/{m['id']}/export?format=docx")
    assert docx.status_code == 200
    assert "wordprocessingml" in docx.headers["content-type"]
    assert 'filename="quarterly-review.docx"' in docx.headers["content-disposition"]
    text = "\n".join(p.text for p in Document(io.BytesIO(docx.content)).paragraphs)
    assert "Hire two engineers." in text and "Quarterly review" in text

    pdf = get(founder, f"/meetings/{m['id']}/export?format=pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    xlsx = get(founder, f"/meetings/{m['id']}/export?format=xlsx")
    wb = load_workbook(io.BytesIO(xlsx.content))
    assert wb.sheetnames == ["Overview", "Action items"]
    assert wb["Overview"]["B1"].value == "Quarterly review"
    assert wb["Action items"]["A2"].value == "Hire two engineers"


def test_export_rejects_unknown_format_and_is_denied_to_members():
    founder, _, member, member_id = _team()
    m = _meeting(founder)
    _approved_item(founder, m["id"], member_id)
    assert get(founder, f"/meetings/{m['id']}/export?format=csv").status_code == 422
    assert get(member, f"/meetings/{m['id']}/export?format=pdf").status_code == 403


def test_meetings_require_sign_in():
    anon = new_client()
    assert get(anon, "/meetings").status_code == 401
    assert post(anon, "/meetings", {"title": "X"}).status_code in (401, 403)
