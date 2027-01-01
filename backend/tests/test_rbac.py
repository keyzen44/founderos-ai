from sqlalchemy import select

from app.core.permissions import PERMISSIONS, ROLE_EXECUTIVE_ASSISTANT, ROLE_FOUNDER, ROLE_PERMISSIONS, ROLE_TEAM_MEMBER, ROLES
from app.database import SessionLocal
from app.models import AuditLog, Role, User
from sqlalchemy import update
from tests.helpers import STRONG_PASSWORD, error_code, get, login, new_client, patch, register


def _setup_team():
    founder = new_client()
    register(founder, "founder@example.com")
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    return founder, member, member_id


def _user_id(email):
    with SessionLocal() as db:
        return db.scalar(select(User.id).where(User.email == email))


def test_role_catalogue_is_seeded_and_consistent():
    with SessionLocal() as db:
        names = {r.name for r in db.scalars(select(Role))}
        assert names == {ROLE_FOUNDER, ROLE_EXECUTIVE_ASSISTANT, ROLE_TEAM_MEMBER} == set(ROLES)
        granted = {r.name: {p.code for p in r.permissions} for r in db.scalars(select(Role))}
    assert granted == {name: set(codes) for name, codes in ROLE_PERMISSIONS.items()}
    for codes in ROLE_PERMISSIONS.values():
        assert codes <= set(PERMISSIONS)


def test_permission_matrix_matches_brief():
    founder = ROLE_PERMISSIONS[ROLE_FOUNDER]
    ea = ROLE_PERMISSIONS[ROLE_EXECUTIVE_ASSISTANT]
    team = ROLE_PERMISSIONS[ROLE_TEAM_MEMBER]
    assert {"roles:manage", "approvals:decide", "users:read"} <= founder
    assert {"meetings:manage", "tasks:manage", "stakeholders:manage", "communications:draft"} <= ea
    assert "approvals:decide" not in ea and "roles:manage" not in ea and "users:read" not in ea
    assert {"tasks:update_progress", "stakeholder_requests:respond", "documents:read"} <= team
    assert "tasks:read_all" not in team and "tasks:manage" not in team and "users:read" not in team


def test_only_founders_can_list_team_members():
    founder, member, _ = _setup_team()
    assert get(founder, "/users").status_code == 200
    assert len(get(founder, "/users").json()["data"]["items"]) == 2
    r = get(member, "/users")
    assert r.status_code == 403
    assert error_code(r) == "PERMISSION_DENIED"


def test_executive_assistant_cannot_manage_users():
    founder, member, member_id = _setup_team()
    patch(founder, f"/users/{member_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    ea = new_client()
    login(ea, "member@example.com", STRONG_PASSWORD)
    assert get(ea, "/auth/me").json()["data"]["user"]["role"] == "EXECUTIVE_ASSISTANT"
    assert get(ea, "/users").status_code == 403
    r = patch(ea, f"/users/{_user_id('founder@example.com')}/role", {"role": "TEAM_MEMBER"})
    assert r.status_code == 403


def test_founder_changes_a_role_and_it_is_audited():
    founder, _, member_id = _setup_team()
    r = patch(founder, f"/users/{member_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    assert r.status_code == 200
    assert r.json()["data"]["user"]["role"] == "EXECUTIVE_ASSISTANT"
    with SessionLocal() as db:
        row = db.scalar(select(AuditLog).where(AuditLog.action == "user.role_changed"))
    assert row is not None
    assert '"from": "TEAM_MEMBER"' in row.details_json and '"to": "EXECUTIVE_ASSISTANT"' in row.details_json


def test_founder_cannot_change_their_own_role():
    founder, _, _ = _setup_team()
    r = patch(founder, f"/users/{_user_id('founder@example.com')}/role", {"role": "TEAM_MEMBER"})
    assert r.status_code == 400
    assert error_code(r) == "SELF_ROLE_CHANGE"


def test_unknown_role_and_unknown_user_are_rejected():
    founder, _, member_id = _setup_team()
    assert patch(founder, f"/users/{member_id}/role", {"role": "SUPERUSER"}).status_code == 422
    r = patch(founder, "/users/99999/role", {"role": "TEAM_MEMBER"})
    assert r.status_code == 404


def test_team_member_cannot_change_roles_even_for_others():
    founder, member, _ = _setup_team()
    third = new_client()
    third_id = register(third, "third@example.com", name="Third Person").json()["data"]["user"]["id"]
    r = patch(member, f"/users/{third_id}/role", {"role": "FOUNDER"})
    assert r.status_code == 403


def test_deactivated_member_loses_access_immediately():
    founder, member, member_id = _setup_team()
    with SessionLocal() as db:
        db.execute(update(User).where(User.id == member_id).values(is_active=False))
        db.commit()
    assert get(member, "/auth/me").status_code == 401
