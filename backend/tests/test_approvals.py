from app.database import SessionLocal
from app.models.audit_log import AuditLog
from tests.helpers import get, new_client, patch, post, register, request

TYPES = ["meeting_change", "communication", "stakeholder_request", "ai_action", "document"]


def _team():
    """Founder, an executive assistant and a team member. Roles are set by the founder, as in the app."""
    founder = new_client()
    register(founder, "founder@example.com")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Ella Assistant").json()["data"]["user"]["id"]
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    assert patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"}).status_code == 200
    return founder, ea, member


def _submit(client, approval_type="communication", title="Send the pilot offer"):
    r = post(client, "/approvals", {"approval_type": approval_type, "title": title, "summary": "Draft attached"})
    assert r.status_code == 201, r.text
    return r.json()["data"]["approval"]


def test_all_five_types_are_offered_and_record_only_types_can_be_submitted(client):
    founder, ea, _ = _team()
    types = [t["value"] for t in get(founder, "/approvals/types").json()["data"]["types"]]
    assert types == TYPES
    for t in ["communication", "stakeholder_request", "ai_action"]:
        item = _submit(ea, t)
        assert item["type"] == t and item["target"] is None and item["changes"] is None


def test_change_types_need_a_target(client):
    _, ea, _ = _team()
    r = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "Move it", "changes": {"location": "Room 2"}})
    assert r.status_code == 422
    r = post(ea, "/approvals", {"approval_type": "document", "title": "Release it"})
    assert r.status_code == 422


def test_record_only_types_refuse_a_target(client):
    _, ea, _ = _team()
    r = post(ea, "/approvals", {"approval_type": "communication", "title": "Send", "target_type": "meeting", "target_id": 1})
    assert r.status_code == 422


def test_unknown_type_and_empty_title_are_refused(client):
    _, ea, _ = _team()
    assert post(ea, "/approvals", {"approval_type": "payroll", "title": "x"}).status_code == 422
    assert post(ea, "/approvals", {"approval_type": "document", "title": "   "}).status_code in (400, 422)


def test_team_member_cannot_submit(client):
    _, _, member = _team()
    assert post(member, "/approvals", {"approval_type": "document", "title": "Report"}).status_code == 403


def test_founder_approves_and_history_records_each_step(client):
    founder, ea, _ = _team()
    item = _submit(ea)
    assert item["status"] == "pending" and item["requester"] == "Ella Assistant"

    r = post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved", "comment": "Go ahead"})
    assert r.status_code == 200, r.text
    decided = r.json()["data"]["approval"]
    assert decided["status"] == "approved" and decided["approver"] == "Asha Founder"
    assert decided["decided_at"] and decided["decision_comment"] == "Go ahead"

    post(ea, f"/approvals/{item['id']}/comments", {"body": "Thanks, sending today."})
    kinds = [e["kind"] for e in get(founder, f"/approvals/{item['id']}/history").json()["data"]["items"]]
    assert kinds == ["submitted", "approved", "comment"]


def test_rejection_is_recorded(client):
    founder, ea, _ = _team()
    item = _submit(ea)
    r = post(founder, f"/approvals/{item['id']}/decision", {"decision": "rejected", "comment": "Not yet"})
    assert r.json()["data"]["approval"]["status"] == "rejected"


def test_an_item_can_only_be_decided_once(client):
    founder, ea, _ = _team()
    item = _submit(ea)
    assert post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"}).status_code == 200
    r = post(founder, f"/approvals/{item['id']}/decision", {"decision": "rejected"})
    assert r.status_code == 409


def test_founder_can_decide_their_own_request_and_it_is_recorded(client):
    founder, _, _ = _team()
    item = _submit(founder)
    r = post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"})
    assert r.status_code == 200
    approval = get(founder, f"/approvals/{item['id']}").json()["data"]["approval"]
    assert approval["status"] == "approved"
    assert approval["approver"] == approval["requester"]


def test_only_approvers_can_decide(client):
    _, ea, _ = _team()
    other = _submit(ea)
    r = post(ea, f"/approvals/{other['id']}/decision", {"decision": "approved"})
    assert r.status_code == 403


def test_requesters_see_only_their_own_items_and_others_get_404(client):
    founder, ea, _ = _team()
    mine = _submit(ea, title="EA item")
    founders_item = _submit(founder, title="Founder item")
    assert [i["title"] for i in get(ea, "/approvals").json()["data"]["items"]] == ["EA item"]
    assert get(ea, f"/approvals/{founders_item['id']}").status_code == 404
    assert post(ea, f"/approvals/{founders_item['id']}/comments", {"body": "hi"}).status_code == 404
    assert len(get(founder, "/approvals").json()["data"]["items"]) == 2
    assert get(founder, f"/approvals/{mine['id']}").status_code == 200


def test_status_filter(client):
    founder, ea, _ = _team()
    a = _submit(ea, title="A")
    _submit(ea, title="B")
    post(founder, f"/approvals/{a['id']}/decision", {"decision": "approved"})
    pending = get(founder, "/approvals?status=pending").json()["data"]["items"]
    assert [i["title"] for i in pending] == ["B"]
    assert get(founder, "/approvals?status=bogus").status_code == 422


def test_decisions_and_submissions_are_audited(client):
    founder, ea, _ = _team()
    item = _submit(ea)
    post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"})
    with SessionLocal() as db:
        actions = {row.action for row in db.query(AuditLog).all()}
    assert {"approval.submit", "approval.approved"} <= actions


def test_empty_comment_is_refused(client):
    _, ea, _ = _team()
    item = _submit(ea)
    assert post(ea, f"/approvals/{item['id']}/comments", {"body": "   "}).status_code in (400, 422)


def _meeting(founder, title="Board prep", location="Office"):
    r = post(founder, "/meetings", {"title": title, "starts_at": "2027-01-11T10:00", "location": location})
    assert r.status_code == 201, r.text
    return r.json()["data"]["meeting"]


def _document(founder, title="Board memo"):
    r = post(founder, "/documents", {"title": title, "doc_type": "memo", "content": "# Memo\n- point"})
    assert r.status_code == 201, r.text
    return r.json()["data"]["document"]


def test_approved_meeting_change_updates_the_meeting_and_is_in_history(client):
    founder, ea, _ = _team()
    meeting = _meeting(founder)
    item = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "Move the board prep",
                                   "target_type": "meeting", "target_id": meeting["id"],
                                   "changes": {"location": "Boardroom", "title": "Board prep (moved)"}}).json()["data"]["approval"]
    assert item["target"] == {"type": "meeting", "id": meeting["id"]}
    assert item["changes"] == {"location": "Boardroom", "title": "Board prep (moved)"}

    decided = post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"}).json()["data"]["approval"]
    assert decided["status"] == "approved" and decided["applied_at"]
    updated = get(founder, f"/meetings/{meeting['id']}").json()["data"]["meeting"]
    assert updated["location"] == "Boardroom" and updated["title"] == "Board prep (moved)"
    kinds = [e["kind"] for e in get(founder, f"/approvals/{item['id']}/history").json()["data"]["items"]]
    assert kinds == ["submitted", "approved", "applied"]


def test_meeting_change_that_fails_leaves_the_request_pending_and_the_meeting_unchanged(client):
    founder, ea, _ = _team()
    meeting = _meeting(founder, location="Office")
    item = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "Bad time", "target_type": "meeting",
                                   "target_id": meeting["id"], "changes": {"starts_at": "2027-01-11T10:00"}}).json()["data"]["approval"]
    # Make the stored change unusable after submission (for example a corrupted value)
    from app.database import SessionLocal
    from app.models.approvals import Approval

    with SessionLocal() as db:
        db.get(Approval, item["id"]).change_json = '{"location": "Dock", "unknown_field": "x"}'
        db.commit()
    r = post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"})
    assert r.status_code == 422
    assert get(founder, f"/approvals/{item['id']}").json()["data"]["approval"]["status"] == "pending"
    assert get(founder, f"/meetings/{meeting['id']}").json()["data"]["meeting"]["location"] == "Office"


def test_meeting_change_is_refused_for_a_meeting_that_no_longer_exists(client):
    founder, ea, _ = _team()
    meeting = _meeting(founder)
    item = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "Move", "target_type": "meeting",
                                   "target_id": meeting["id"], "changes": {"location": "Dock"}}).json()["data"]["approval"]
    assert request(founder, "DELETE", f"/meetings/{meeting['id']}").status_code in (200, 204)
    assert post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"}).status_code == 404
    assert get(founder, f"/approvals/{item['id']}").json()["data"]["approval"]["status"] == "pending"


def test_unknown_meeting_field_and_missing_meeting_are_refused_at_submit(client):
    founder, ea, _ = _team()
    meeting = _meeting(founder)
    bad_field = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "x", "target_type": "meeting",
                                        "target_id": meeting["id"], "changes": {"status": "cancelled"}})
    assert bad_field.status_code == 422
    missing = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "x", "target_type": "meeting",
                                      "target_id": 99999, "changes": {"location": "Dock"}})
    assert missing.status_code == 404


def test_approved_document_request_releases_the_document(client):
    founder, ea, _ = _team()
    doc = _document(founder)
    item = post(ea, "/approvals", {"approval_type": "document", "title": "Release the memo",
                                   "target_type": "document", "target_id": doc["id"]}).json()["data"]["approval"]
    assert get(founder, f"/documents/{doc['id']}").json()["data"]["document"]["released_at"] is None
    post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"})
    released = get(founder, f"/documents/{doc['id']}").json()["data"]["document"]
    assert released["released_at"] is not None
    assert "Released the document" in str(get(founder, f"/approvals/{item['id']}/history").json()["data"]["items"])


def test_rejected_change_does_not_touch_the_meeting(client):
    founder, ea, _ = _team()
    meeting = _meeting(founder, location="Office")
    item = post(ea, "/approvals", {"approval_type": "meeting_change", "title": "Move", "target_type": "meeting",
                                   "target_id": meeting["id"], "changes": {"location": "Dock"}}).json()["data"]["approval"]
    post(founder, f"/approvals/{item['id']}/decision", {"decision": "rejected", "comment": "No"})
    assert get(founder, f"/meetings/{meeting['id']}").json()["data"]["meeting"]["location"] == "Office"
    assert get(founder, f"/approvals/{item['id']}").json()["data"]["approval"]["applied_at"] is None
