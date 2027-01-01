from sqlalchemy import select

from app.database import SessionLocal
from app.models import CalendarEventChange
from tests.helpers import error_code, get, new_client, patch, post, register


def _team():
    founder = new_client()
    register(founder, "founder@example.com")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Priya Assistant").json()["data"]["user"]["id"]
    patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    return founder, ea, member


def _event(**overrides):
    body = {
        "title": "Board sync",
        "timezone": "Asia/Kolkata",
        "starts_at": "2027-01-10T09:00",
        "ends_at": "2027-01-10T10:00",
    }
    body.update(overrides)
    return body


def _list(client, start="2027-01-01T00:00", end="2027-02-01T00:00"):
    return get(client, f"/calendar/events?start={start}&end={end}")


def test_event_is_stored_in_utc_and_shown_in_local_time():
    founder, _, _ = _team()
    r = post(founder, "/calendar/events", _event())
    assert r.status_code == 201
    ev = r.json()["data"]["event"]
    assert ev["timezone"] == "Asia/Kolkata"
    assert ev["starts_at"].startswith("2027-01-10T03:30:00")
    assert ev["starts_local"] == "2027-01-10T09:00"


def test_default_timezone_is_asia_kolkata_for_listing():
    founder, _, _ = _team()
    post(founder, "/calendar/events", _event())
    r = _list(founder)
    assert r.json()["data"]["timezone"] == "Asia/Kolkata"
    assert [i["title"] for i in r.json()["data"]["items"]] == ["Board sync"]


def test_overlapping_event_is_a_conflict_until_confirmed():
    founder, _, _ = _team()
    first = post(founder, "/calendar/events", _event()).json()["data"]["event"]
    clash = post(founder, "/calendar/events", _event(title="Investor call", starts_at="2027-01-10T09:30", ends_at="2027-01-10T10:30"))
    assert clash.status_code == 409
    body = clash.json()["error"]
    assert body["code"] == "SCHEDULE_CONFLICT"
    assert [d["event_id"] for d in body["details"]] == [first["id"]]

    saved = post(founder, "/calendar/events", _event(title="Investor call", starts_at="2027-01-10T09:30", ends_at="2027-01-10T10:30", confirm_conflicts=True))
    assert saved.status_code == 201


def test_back_to_back_events_do_not_conflict():
    founder, _, _ = _team()
    post(founder, "/calendar/events", _event())
    r = post(founder, "/calendar/events", _event(title="Next", starts_at="2027-01-10T10:00", ends_at="2027-01-10T11:00"))
    assert r.status_code == 201


def test_conflict_check_can_be_switched_off():
    founder, _, _ = _team()
    post(founder, "/calendar/events", _event())
    r = post(founder, "/calendar/events", _event(check_conflicts=False))
    assert r.status_code == 201


def test_recurring_series_expands_and_honours_until_date():
    founder, _, _ = _team()
    post(founder, "/calendar/events", _event(recurrence="daily", recurrence_until="2027-01-14"))
    items = _list(founder, "2027-01-01T00:00", "2027-01-31T00:00").json()["data"]["items"]
    assert len(items) == 5
    assert all(i["is_recurring"] for i in items)
    assert items[-1]["occurrence_starts_local"] == "2027-01-14T09:00"


def test_list_rejects_bad_ranges():
    founder, _, _ = _team()
    assert _list(founder, "2027-02-01T00:00", "2027-01-01T00:00").status_code == 422
    r = _list(founder, "2027-01-01T00:00", "2027-12-31T00:00")
    assert r.status_code == 422
    assert error_code(r) == "VALIDATION_ERROR"


def test_invalid_timezone_and_reversed_times_are_rejected():
    founder, _, _ = _team()
    bad_tz = post(founder, "/calendar/events", _event(timezone="Mars/Olympus"))
    assert bad_tz.status_code == 422
    reversed_ = post(founder, "/calendar/events", _event(starts_at="2027-01-10T11:00", ends_at="2027-01-10T10:00"))
    assert reversed_.status_code == 422
    assert any(d["field"] == "ends_at" for d in reversed_.json()["error"]["details"])


def test_bad_meeting_link_and_attendee_email_are_rejected():
    founder, _, _ = _team()
    assert post(founder, "/calendar/events", _event(meeting_link="javascript:alert(1)")).status_code == 422
    assert post(founder, "/calendar/events", _event(attendees=["not-an-email"])).status_code == 422


def test_reschedule_is_recorded_in_history_with_actor():
    founder, _, _ = _team()
    ev = post(founder, "/calendar/events", _event()).json()["data"]["event"]
    r = patch(founder, f"/calendar/events/{ev['id']}", {"starts_at": "2027-01-11T09:00", "ends_at": "2027-01-11T10:00"})
    assert r.status_code == 200
    history = get(founder, f"/calendar/events/{ev['id']}/history").json()["data"]["items"]
    assert history[0]["action"] == "rescheduled"
    assert history[0]["actor"]["full_name"] == "Asha Founder"
    assert "starts_at" in history[0]["changes"]


def test_title_only_edit_is_logged_as_updated():
    founder, _, _ = _team()
    ev = post(founder, "/calendar/events", _event()).json()["data"]["event"]
    patch(founder, f"/calendar/events/{ev['id']}", {"title": "Board sync (final)"})
    history = get(founder, f"/calendar/events/{ev['id']}/history").json()["data"]["items"]
    assert history[0]["action"] == "updated"
    assert history[0]["changes"] == {"title": {"from": "Board sync", "to": "Board sync (final)"}}


def test_no_op_edit_writes_no_history():
    founder, _, _ = _team()
    ev = post(founder, "/calendar/events", _event()).json()["data"]["event"]
    patch(founder, f"/calendar/events/{ev['id']}", {"title": "Board sync"})
    with SessionLocal() as db:
        rows = list(db.scalars(select(CalendarEventChange)))
    assert [r.action for r in rows] == ["created"]


def test_changing_only_the_zone_keeps_the_same_instant():
    founder, _, _ = _team()
    ev = post(founder, "/calendar/events", _event()).json()["data"]["event"]
    updated = patch(founder, f"/calendar/events/{ev['id']}", {"timezone": "Europe/Amsterdam"}).json()["data"]["event"]
    assert updated["starts_at"] == ev["starts_at"]
    assert updated["starts_local"] == "2027-01-10T04:30"


def test_deleted_event_disappears_and_is_not_found():
    founder, _, _ = _team()
    ev = post(founder, "/calendar/events", _event()).json()["data"]["event"]
    from tests.helpers import error_code as code
    from tests.helpers import request
    assert request(founder, "DELETE", f"/calendar/events/{ev['id']}").status_code == 200
    assert _list(founder).json()["data"]["items"] == []
    r = get(founder, f"/calendar/events/{ev['id']}")
    assert r.status_code == 404 and code(r) == "NOT_FOUND"


def test_team_members_can_view_but_not_change_the_calendar():
    founder, _, member = _team()
    post(founder, "/calendar/events", _event())
    assert _list(member).status_code == 200
    r = post(member, "/calendar/events", _event(title="Sneaky"))
    assert r.status_code == 403
    assert error_code(r) == "PERMISSION_DENIED"


def test_executive_assistant_can_manage_the_calendar():
    _, ea, _ = _team()
    assert post(ea, "/calendar/events", _event(title="Delegated")).status_code == 201


def test_calendar_requires_sign_in():
    anonymous = new_client()
    assert _list(anonymous).status_code == 401
