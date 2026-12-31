from app.database import SessionLocal
from app.models.audit_log import AuditLog
from tests.helpers import get, new_client, patch, post, register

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


def test_all_five_types_are_offered_and_can_be_submitted(client):
    founder, ea, _ = _team()
    types = [t["value"] for t in get(founder, "/approvals/types").json()["data"]["types"]]
    assert types == TYPES
    for t in TYPES:
        assert _submit(ea, t)["type"] == t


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


def test_nobody_decides_their_own_request(client):
    founder, _, _ = _team()
    item = _submit(founder)
    r = post(founder, f"/approvals/{item['id']}/decision", {"decision": "approved"})
    assert r.status_code == 403
    assert get(founder, f"/approvals/{item['id']}").json()["data"]["approval"]["status"] == "pending"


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
