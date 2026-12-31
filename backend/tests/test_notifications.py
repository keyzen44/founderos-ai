from app.database import SessionLocal
from app.services.notifications import service as svc
from tests.helpers import get, login, new_client, post, put, register


def _founder_and_member():
    founder = new_client()
    register(founder, "founder@example.com")
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, member


def _ids_for(email):
    from app.models.user import User

    with SessionLocal() as db:
        return db.query(User).filter(User.email == email).one().id


def _notify(email, **kw):
    with SessionLocal() as db:
        row = svc.notify(db, _ids_for(email), **kw)
        db.commit()
        return row.id if row else None


def test_each_user_sees_only_their_own_notifications(client):
    founder, member = _founder_and_member()
    _notify("founder@example.com", kind="test", title="For the founder")
    _notify("member@example.com", kind="test", title="For Ravi")

    mine = get(founder, "/notifications").json()["data"]
    assert [i["title"] for i in mine["items"]] == ["For the founder"]
    assert mine["unread_count"] == 1
    assert [i["title"] for i in get(member, "/notifications").json()["data"]["items"]] == ["For Ravi"]


def test_another_users_notification_cannot_be_marked_read(client):
    founder, member = _founder_and_member()
    row = _notify("founder@example.com", kind="test", title="Private")
    r = post(member, f"/notifications/{row}/read")
    assert r.status_code == 404
    assert get(founder, "/notifications/unread-count").json()["data"]["unread_count"] == 1


def test_mark_read_and_mark_all_read(client):
    founder, _ = _founder_and_member()
    first = _notify("founder@example.com", kind="test", title="One")
    _notify("founder@example.com", kind="test", title="Two")

    r = post(founder, f"/notifications/{first}/read")
    assert r.status_code == 200 and r.json()["data"]["notification"]["read"] is True
    assert get(founder, "/notifications/unread-count").json()["data"]["unread_count"] == 1
    assert get(founder, "/notifications?unread=true").json()["data"]["items"][0]["title"] == "Two"

    assert post(founder, "/notifications/read-all").json()["data"]["marked"] == 1
    assert get(founder, "/notifications/unread-count").json()["data"]["unread_count"] == 0


def test_same_dedupe_key_is_stored_once(client):
    _founder_and_member()
    assert _notify("founder@example.com", kind="deadline", title="Due", dedupe_key="task:5:due") is not None
    assert _notify("founder@example.com", kind="deadline", title="Due", dedupe_key="task:5:due") is None
    assert get(_session_client("founder@example.com"), "/notifications").json()["data"]["unread_count"] == 1


def test_unknown_priority_is_refused(client):
    _founder_and_member()
    import pytest

    with SessionLocal() as db:
        with pytest.raises(ValueError):
            svc.notify(db, _ids_for("founder@example.com"), kind="x", title="x", priority="loud")


def test_notifications_require_sign_in(client):
    anon = new_client()
    assert get(anon, "/notifications").status_code == 401


def _session_client(email):
    c = new_client()
    login(c, email)
    return c


def test_switching_a_kind_off_stops_new_notifications_only_for_that_user(client):
    founder, member = _founder_and_member()
    r = put(founder, "/notifications/preferences", {"kinds": {"deadline": False}})
    assert r.status_code == 200, r.text
    items = {i["kind"]: i["enabled"] for i in r.json()["data"]["items"]}
    assert items["deadline"] is False and items["weekly_report"] is True

    assert _notify("founder@example.com", kind="deadline", title="Muted", dedupe_key="muted-1") is None
    assert _notify("member@example.com", kind="deadline", title="Heard", dedupe_key="heard-1") is not None
    assert get(founder, "/notifications").json()["data"]["items"] == []


def test_system_notices_cannot_be_switched_off(client):
    founder, _ = _founder_and_member()
    r = put(founder, "/notifications/preferences", {"kinds": {"test": False}})
    assert r.status_code == 422
    assert _notify("founder@example.com", kind="test", title="Still delivered") is not None


def test_preferences_are_per_user_and_can_be_switched_back_on(client):
    founder, member = _founder_and_member()
    put(founder, "/notifications/preferences", {"kinds": {"weekly_report": False}})
    put(founder, "/notifications/preferences", {"kinds": {"weekly_report": True}})
    mine = {i["kind"]: i["enabled"] for i in get(member, "/notifications/preferences").json()["data"]["items"]}
    assert mine["weekly_report"] is True
    assert _notify("founder@example.com", kind="weekly_report", title="Back on", dedupe_key="w-1") is not None


def test_list_sorts_urgent_first_and_filters_by_minimum_priority(client):
    _founder_and_member()
    for priority in ("low", "urgent", "normal", "high"):
        _notify("founder@example.com", kind="deadline", title=f"{priority} item", priority=priority)
    session = _session_client("founder@example.com")

    items = get(session, "/notifications").json()["data"]["items"]
    assert [n["priority"] for n in items] == ["urgent", "high", "normal", "low"]

    high_up = get(session, "/notifications?priority=high").json()["data"]["items"]
    assert [n["priority"] for n in high_up] == ["urgent", "high"]
    assert get(session, "/notifications?priority=loud").status_code == 422
