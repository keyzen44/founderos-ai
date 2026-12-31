import io

import pytest
from docx import Document as DocxDocument

from app.services.communications.templates import KINDS, TONES, render, required_fields, validate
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


def _fields(kind):
    values = {"name": "Meera", "topic": "the term sheet", "date": "2027-01-15", "time": "10:00", "place": "Office",
              "new_date": "2027-01-16", "reason": "a conflict", "issue": "the delay", "owner": "Ravi",
              "contact": "Dana", "purpose": "the pilot", "decision": "the offer", "status": "on track",
              "ask": "a review", "impact": "the launch", "next_step": "a call"}
    return {k: values.get(k, "x") for k in required_fields(kind)}


def _draft(client, kind="follow_up", tone="formal", recipient="meera@example.com", **extra):
    body = {"kind": kind, "tone": tone, "recipient": recipient, "fields": _fields(kind), **extra}
    r = post(client, "/emails", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["draft"]


# --- email templates -----------------------------------------------------------

def test_every_kind_renders_in_every_tone_without_placeholders():
    for kind in KINDS:
        for tone in TONES:
            fields = validate(kind, tone, _fields(kind))
            subject, body = render(kind, tone, fields)
            assert subject and body
            assert "{" not in subject and "{" not in body


def test_tones_change_only_greeting_thanks_and_closing():
    fields = validate("follow_up", "formal", _fields("follow_up"))
    _, formal = render("follow_up", "formal", fields)
    _, direct = render("follow_up", "direct", fields)
    assert formal != direct
    # Strip the parts a tone is allowed to change; what remains must be identical.
    def facts(text, tone):
        t = TONES[tone]
        lines = [ln for ln in text.split("\n") if ln.strip()]
        return [ln for ln in lines if ln not in (t["greeting"].format(name="Meera"), t["fallback"], t["thanks"], t["close"])]
    assert facts(formal, "formal") == facts(direct, "direct")


def test_missing_required_fact_is_rejected():
    with pytest.raises(Exception):
        validate("reminder", "formal", {})


# --- email drafts --------------------------------------------------------------

def test_draft_is_created_from_template_and_versioned():
    founder, _, _ = _team()
    d = _draft(founder)
    assert d["status"] == "draft"
    assert d["subject"].startswith("Following up")
    edited = patch(founder, f"/emails/{d['id']}", {"body": "Changed body."}).json()["data"]["draft"]
    assert edited["body"] == "Changed body."
    versions = edited.get("versions") or []
    assert len(versions) >= 2


def test_invalid_recipient_is_rejected():
    founder, _, _ = _team()
    r = post(founder, "/emails", {"kind": "follow_up", "fields": _fields("follow_up"), "recipient": "not-an-address"})
    assert r.status_code in (400, 422)


def test_unknown_kind_or_tone_is_rejected():
    founder, _, _ = _team()
    assert post(founder, "/emails", {"kind": "spam", "fields": {}}).status_code == 422
    assert post(founder, "/emails", {"kind": "follow_up", "tone": "rude", "fields": _fields("follow_up")}).status_code == 422


def test_team_member_cannot_draft_email():
    _, _, member = _team()
    assert get(member, "/emails").status_code == 403
    assert post(member, "/emails", {"kind": "follow_up", "fields": _fields("follow_up")}).status_code == 403


def test_confirm_requires_explicit_tick_and_records_no_send():
    founder, _, _ = _team()
    d = _draft(founder)
    assert post(founder, f"/emails/{d['id']}/confirm", {"confirm": False}).status_code == 422
    r = post(founder, f"/emails/{d['id']}/confirm", {"confirm": True})
    assert r.status_code == 200, r.text
    body = r.json()["data"]["draft"]
    assert body["status"] == "confirmed"
    assert body.get("send_status") == "not_sent_by_app"


def test_confirmed_draft_is_locked_and_cannot_be_deleted():
    founder, _, _ = _team()
    d = _draft(founder)
    post(founder, f"/emails/{d['id']}/confirm", {"confirm": True})
    assert patch(founder, f"/emails/{d['id']}", {"body": "Sneaky"}).status_code == 409
    assert request(founder, "DELETE", f"/emails/{d['id']}").status_code == 409


def test_assistant_cannot_confirm_founders_draft():
    founder, ea, _ = _team()
    d = _draft(founder)
    assert post(ea, f"/emails/{d['id']}/confirm", {"confirm": True}).status_code == 403


def test_assistant_can_confirm_own_draft():
    _, ea, _ = _team()
    d = _draft(ea)
    assert post(ea, f"/emails/{d['id']}/confirm", {"confirm": True}).status_code == 200


def test_ai_actions_report_unavailable_honestly():
    founder, _, _ = _team()
    d = _draft(founder)
    r = post(founder, f"/emails/{d['id']}/ai/proofread")
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "unavailable"


def test_catalogue_lists_nine_kinds_and_six_tones():
    founder, _, _ = _team()
    data = get(founder, "/emails/catalogue").json()["data"]
    assert len(data["kinds"]) == 9
    assert len(data["tones"]) == 6


# --- documents -----------------------------------------------------------------

def _doc(client, **overrides):
    body = {"title": "Board update Q1", "doc_type": "board_update", "content": "# Summary\n\nRevenue grew.", **overrides}
    r = post(client, "/documents", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["document"]


def test_catalogue_lists_nine_document_types():
    founder, _, _ = _team()
    assert len(get(founder, "/documents/catalogue").json()["data"]["types"]) == 9


def test_template_document_is_filled_and_versioned():
    founder, _, _ = _team()
    d = _doc(founder, use_template=True, doc_type="memo", fields={"to": "Board", "subject": "Hiring"})
    assert "Board" in d["content"]
    updated = patch(founder, f"/documents/{d['id']}", {"content": "New text", "note": "Rewrote"}).json()["data"]["document"]
    assert updated["content"] == "New text"
    assert len(get(founder, f"/documents/{d['id']}").json()["data"]["document"]["versions"]) >= 2


def test_restore_puts_old_content_back():
    founder, _, _ = _team()
    d = _doc(founder)
    patch(founder, f"/documents/{d['id']}", {"content": "Second"})
    r = post(founder, f"/documents/{d['id']}/restore/1")
    assert r.status_code == 200, r.text
    assert r.json()["data"]["document"]["content"].startswith("# Summary")


def test_docx_and_pdf_exports_are_real_files():
    founder, _, _ = _team()
    d = _doc(founder)
    docx = request(founder, "GET", f"/documents/{d['id']}/export?format=docx")
    assert docx.status_code == 200
    assert docx.content[:2] == b"PK"
    assert "wordprocessingml" in docx.headers["content-type"]
    pdf = request(founder, "GET", f"/documents/{d['id']}/export?format=pdf")
    assert pdf.status_code == 200
    assert pdf.content[:5] == b"%PDF-"
    assert request(founder, "GET", f"/documents/{d['id']}/export?format=odt").status_code == 422


def _docx_bytes(text):
    buf = io.BytesIO()
    doc = DocxDocument()
    doc.add_heading("Uploaded heading", level=1)
    doc.add_paragraph(text)
    doc.save(buf)
    return buf.getvalue()


def test_upload_docx_keeps_original_bytes_and_checksum():
    import hashlib

    founder, _, _ = _team()
    raw = _docx_bytes("Original paragraph text.")
    files = {"file": ("plan.docx", raw, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    headers = {"X-CSRF-Token": ensure_csrf(founder)}
    r = founder.post("/api/v1/documents/upload?visibility=private", files=files, headers=headers)
    assert r.status_code == 201, r.text
    doc = r.json()["data"]["document"]
    assert "Original paragraph text." in doc["content"]
    original = founder.get(f"/api/v1/documents/{doc['id']}/original")
    assert original.status_code == 200
    assert original.content == raw
    assert original.headers["X-Content-SHA256"] == hashlib.sha256(raw).hexdigest()


def test_upload_rejects_unsupported_type_and_oversize():
    founder, _, _ = _team()
    r = founder.post(
        "/api/v1/documents/upload", files={"file": ("evil.exe", b"MZ", "application/octet-stream")}, headers={"X-CSRF-Token": ensure_csrf(founder)}
    )
    assert r.status_code == 422, r.text
    big = b"a" * (10 * 1024 * 1024 + 1)
    r = founder.post("/api/v1/documents/upload", files={"file": ("big.txt", big, "text/plain")}, headers={"X-CSRF-Token": ensure_csrf(founder)})
    assert r.status_code == 413, r.text


def test_team_member_sees_only_team_documents_and_cannot_search_content():
    founder, _, member = _team()
    private = _doc(founder, title="Private plan", content="secret salary numbers")
    team = _doc(founder, title="Team handbook", visibility="team", content="welcome text")
    assert get(member, f"/documents/{private['id']}").status_code == 404
    assert get(member, f"/documents/{team['id']}").status_code == 200
    ids = [d["id"] for d in get(member, "/documents").json()["data"]["items"]]
    assert team["id"] in ids and private["id"] not in ids
    assert get(member, "/documents?q=salary").json()["data"]["items"] == []
    assert post(member, "/documents", {"title": "Nope"}).status_code == 403


def test_deleted_document_is_hidden():
    founder, _, _ = _team()
    d = _doc(founder)
    assert request(founder, "DELETE", f"/documents/{d['id']}").status_code == 200
    assert get(founder, f"/documents/{d['id']}").status_code == 404
