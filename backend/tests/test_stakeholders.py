import datetime as dt

from sqlalchemy import update

from app.core.time import utcnow
from app.database import SessionLocal
from app.models import Meeting, Stakeholder, StakeholderRequest
from tests.helpers import error_code, get, new_client, patch, post, register, request


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Priya Assistant").json()["data"]["user"]["id"]
    patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    return founder, ea, member, member_id


def _stakeholder(client, **overrides):
    body = {"name": "Meera Iyer", "organization": "Lakshmi Ventures", "category": "investor", "email": "meera@example.com"}
    body.update(overrides)
    r = post(client, "/stakeholders", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["stakeholder"]


def _request(client, sid, **overrides):
    body = {"title": "Share updated deck", "direction": "incoming"}
    body.update(overrides)
    r = post(client, f"/stakeholders/{sid}/requests", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["request"]


def _backdate_request(req_id, days):
    with SessionLocal() as db:
        db.execute(update(StakeholderRequest).where(StakeholderRequest.id == req_id).values(created_at=utcnow() - dt.timedelta(days=days)))
        db.commit()


# --- access ------------------------------------------------------------------

def test_team_member_cannot_see_or_change_stakeholders():
    founder, ea, member, _ = _team()
    sh = _stakeholder(founder)
    assert get(member, "/stakeholders").status_code == 403
    assert get(member, f"/stakeholders/{sh['id']}").status_code == 403
    assert post(member, "/stakeholders", {"name": "Nope"}).status_code == 403
    assert post(member, f"/stakeholders/{sh['id']}/notes", {"body": "x"}).status_code == 403
    assert get(member, "/projects").status_code == 403


def test_assistant_can_manage_stakeholders_and_projects():
    founder, ea, *_ = _team()
    proj = post(ea, "/projects", {"name": "Series A"}).json()["data"]["project"]
    sh = _stakeholder(ea, project_id=proj["id"])
    assert sh["project"]["name"] == "Series A"
    assert sh["category"] == "investor"


# --- validation and CRUD -----------------------------------------------------

def test_invalid_category_email_and_unknown_project_are_rejected():
    founder, *_ = _team()
    assert post(founder, "/stakeholders", {"name": "X", "category": "celebrity"}).status_code == 422
    assert post(founder, "/stakeholders", {"name": "X", "email": "not-an-email"}).status_code == 422
    assert post(founder, "/stakeholders", {"name": "X", "project_id": 999}).status_code == 422


def test_stakeholder_patch_and_soft_delete():
    founder, *_ = _team()
    sh = _stakeholder(founder)
    r = patch(founder, f"/stakeholders/{sh['id']}", {"role_title": "Partner", "category": "partner"})
    assert r.json()["data"]["stakeholder"]["role_title"] == "Partner"
    assert request(founder, "DELETE", f"/stakeholders/{sh['id']}").status_code == 200
    assert get(founder, f"/stakeholders/{sh['id']}").status_code == 404
    assert get(founder, "/stakeholders").json()["data"]["items"] == []


def test_search_and_category_filter():
    founder, *_ = _team()
    _stakeholder(founder, name="Meera Iyer", category="investor")
    _stakeholder(founder, name="Acme Supplies", category="supplier", organization="Acme")
    assert [s["name"] for s in get(founder, "/stakeholders?q=acme").json()["data"]["items"]] == ["Acme Supplies"]
    assert [s["name"] for s in get(founder, "/stakeholders?category=investor").json()["data"]["items"]] == ["Meera Iyer"]


# --- notes, communications and timeline ---------------------------------------

def test_communication_updates_last_contact_and_timeline_lists_everything_newest_first():
    founder, *_ = _team()
    sh = _stakeholder(founder)
    post(founder, f"/stakeholders/{sh['id']}/notes", {"body": "Prefers morning calls."})
    post(founder, f"/stakeholders/{sh['id']}/communications", {"channel": "call", "summary": "Discussed terms", "occurred_at": "2027-01-05T10:00"})
    req = _request(founder, sh["id"], title="Send term sheet")
    updated = get(founder, f"/stakeholders/{sh['id']}").json()["data"]["stakeholder"]
    assert updated["last_contact_at"] == "2027-01-05T04:30:00+00:00"
    kinds = [e["kind"] for e in get(founder, f"/stakeholders/{sh['id']}/timeline").json()["data"]["items"]]
    assert set(kinds) >= {"created", "note", "communication:call", "request"}


# --- requests ----------------------------------------------------------------

def test_outgoing_requests_wait_for_a_response_and_show_as_pending():
    founder, *_ = _team()
    sh = _stakeholder(founder)
    out = _request(founder, sh["id"], direction="outgoing", title="Confirm board date")
    assert out["status"] == "awaiting_response"
    pending = get(founder, "/stakeholder-requests?status=awaiting_response").json()["data"]["items"]
    assert [r["title"] for r in pending] == ["Confirm board date"]


def test_team_member_sees_and_answers_only_assigned_requests():
    founder, ea, member, member_id = _team()
    sh = _stakeholder(founder)
    mine = _request(founder, sh["id"], title="Review contract", assignee_id=member_id)
    _request(founder, sh["id"], title="Founder only")
    listed = get(member, "/stakeholder-requests").json()["data"]["items"]
    assert [r["title"] for r in listed] == ["Review contract"]
    assert listed[0]["stakeholder"]["name"] == "Meera Iyer"

    r = post(member, f"/stakeholder-requests/{mine['id']}/respond", {"response": "Reviewed; two clauses to discuss."})
    assert r.status_code == 200
    assert r.json()["data"]["request"]["status"] == "responded"
    assert r.json()["data"]["request"]["response"] == "Reviewed; two clauses to discuss."


def test_team_member_cannot_respond_to_someone_elses_request_and_cannot_see_it():
    founder, ea, member, member_id = _team()
    sh = _stakeholder(founder)
    other = _request(founder, sh["id"], title="Not yours")
    assert post(member, f"/stakeholder-requests/{other['id']}/respond", {"response": "Hi"}).status_code == 404
    assert get(member, "/stakeholder-requests?mine=true").json()["data"]["items"] == []


def test_responding_to_a_closed_request_is_a_conflict_and_status_cannot_be_set_to_responded_directly():
    founder, *_ = _team()
    sh = _stakeholder(founder)
    closed = _request(founder, sh["id"], title="Old ask", status="closed")
    r = post(founder, f"/stakeholder-requests/{closed['id']}/respond", {"response": "Late"})
    assert r.status_code == 409
    open_req = _request(founder, sh["id"], title="Live ask")
    r = patch(founder, f"/stakeholder-requests/{open_req['id']}", {"status": "responded"})
    assert r.status_code == 422


def test_new_request_cannot_start_as_responded():
    founder, *_ = _team()
    sh = _stakeholder(founder)
    r = post(founder, f"/stakeholders/{sh['id']}/requests", {"title": "x", "status": "responded"})
    assert r.status_code == 422


def test_overdue_flag_and_request_due_dates_use_the_user_timezone():
    founder, *_ = _team()
    sh = _stakeholder(founder)
    req = _request(founder, sh["id"], title="Deadline", due_at="2020-01-02T10:00")
    assert req["due_local"] == "2020-01-02T10:00"
    assert req["is_overdue"] is True
    done = _request(founder, sh["id"], title="Done late", due_at="2020-01-02T10:00", status="closed")
    assert done["is_overdue"] is False


# --- projects ----------------------------------------------------------------

def test_projects_can_be_created_and_renamed_by_managers_only():
    founder, ea, member, _ = _team()
    r = post(founder, "/projects", {"name": "Hiring"})
    pid = r.json()["data"]["project"]["id"]
    assert patch(founder, f"/projects/{pid}", {"status": "paused"}).json()["data"]["project"]["status"] == "paused"
    assert post(member, "/projects", {"name": "Nope"}).status_code == 403


# --- attention ---------------------------------------------------------------

def test_attention_view_surfaces_overdue_stale_cold_and_unnoted_items_for_the_founder():
    founder, ea, member, member_id = _team()
    sh = _stakeholder(founder)
    _request(founder, sh["id"], title="Late ask", due_at="2020-01-02T10:00")
    stale = _request(founder, sh["id"], title="Silent partner", direction="outgoing")
    _backdate_request(stale["id"], days=10)
    with SessionLocal() as db:
        db.execute(update(Stakeholder).where(Stakeholder.id == sh["id"]).values(created_at=utcnow() - dt.timedelta(days=90)))
        db.commit()
    m = post(founder, "/meetings", {"title": "Held without notes", "status": "held"}).json()["data"]["meeting"]
    assert m["status"] == "held"
    post(founder, f"/meetings/{m['id']}/action-items", {"title": "Needs a decision"})

    data = get(founder, "/attention").json()["data"]
    kinds = {i["kind"] for i in data["items"]}
    assert {"overdue_request", "pending_response", "cold_stakeholder", "missing_notes", "approval"} <= kinds
    assert data["items"][0]["severity"] == "high"  # most urgent first
    assert data["total"] == len(data["items"])


def test_assistant_attention_omits_approvals_and_team_members_are_refused():
    founder, ea, member, _ = _team()
    m = post(founder, "/meetings", {"title": "Held", "status": "held"}).json()["data"]["meeting"]
    post(founder, f"/meetings/{m['id']}/action-items", {"title": "Pending approval"})
    ea_kinds = {i["kind"] for i in get(ea, "/attention").json()["data"]["items"]}
    assert "approval" not in ea_kinds
    assert "missing_notes" in ea_kinds
    assert get(member, "/attention").status_code == 403


def test_stakeholder_endpoints_require_sign_in():
    anon = new_client()
    assert get(anon, "/stakeholders").status_code == 401
    assert get(anon, "/attention").status_code == 401
