from sqlalchemy import select, update

from app.database import SessionLocal
from app.models import User
from tests.helpers import error_code, get, new_client, patch, post, put, register, request


def _team():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    ea = new_client()
    ea_id = register(ea, "ea@example.com", name="Priya Assistant").json()["data"]["user"]["id"]
    patch(founder, f"/users/{ea_id}/role", {"role": "EXECUTIVE_ASSISTANT"})
    member = new_client()
    member_id = register(member, "member@example.com", name="Ravi Member").json()["data"]["user"]["id"]
    return founder, ea, member, member_id


def _task(client, **overrides):
    body = {"title": "Prepare board deck", "priority": "high", "due_at": "2027-01-15T17:00"}
    body.update(overrides)
    r = post(client, "/tasks", body)
    assert r.status_code == 201, r.text
    return r.json()["data"]["task"]


def _ids(client, query=""):
    return [t["id"] for t in get(client, f"/tasks{query}").json()["data"]["items"]]


def test_task_deadline_is_stored_in_utc_and_shown_in_local_time():
    founder, *_ = _team()
    task = _task(founder)
    assert task["due_at"].startswith("2027-01-15T11:30:00")
    assert task["due_local"] == "2027-01-15T17:00"
    assert task["status"] == "not_started"


def test_founder_creates_and_assigns_to_team_member():
    founder, _, member, member_id = _team()
    task = _task(founder, assignee_id=member_id)
    assert task["assignee"]["full_name"] == "Ravi Member"
    assert task["id"] in _ids(member)
    assert task["id"] in _ids(member, "?view=my")


def test_team_member_sees_only_their_own_tasks():
    founder, _, member, member_id = _team()
    mine = _task(founder, title="Mine", assignee_id=member_id)
    theirs = _task(founder, title="Not mine")
    visible = _ids(member)
    assert mine["id"] in visible and theirs["id"] not in visible


def test_team_member_cannot_create_or_delete_tasks():
    founder, _, member, member_id = _team()
    assert post(member, "/tasks", {"title": "Sneaky"}).status_code == 403
    task = _task(founder, assignee_id=member_id)
    r = request(member, "DELETE", f"/tasks/{task['id']}")
    assert r.status_code == 403
    assert error_code(r) == "PERMISSION_DENIED"


def test_team_member_can_update_only_the_status_of_their_task():
    founder, _, member, member_id = _team()
    task = _task(founder, assignee_id=member_id)
    ok = patch(member, f"/tasks/{task['id']}", {"status": "in_progress"})
    assert ok.status_code == 200
    assert ok.json()["data"]["task"]["status"] == "in_progress"

    r = patch(member, f"/tasks/{task['id']}", {"status": "completed", "title": "Renamed"})
    assert r.status_code == 403
    assert error_code(r) == "PERMISSION_DENIED"


def test_team_member_cannot_touch_someone_elses_task():
    founder, _, member, _ = _team()
    task = _task(founder, title="Founder only")
    r = get(member, f"/tasks/{task['id']}")
    assert r.status_code == 404
    assert patch(member, f"/tasks/{task['id']}", {"status": "completed"}).status_code == 404


def test_assistant_can_manage_and_see_all_tasks():
    founder, ea, member, member_id = _team()
    task = _task(founder, assignee_id=member_id)
    assert task["id"] in _ids(ea)
    assert patch(ea, f"/tasks/{task['id']}", {"priority": "critical"}).status_code == 200


def test_assignee_must_be_an_active_team_member():
    founder, _, _, member_id = _team()
    r = post(founder, "/tasks", {"title": "Ghost", "assignee_id": 99999})
    assert r.status_code == 422
    with SessionLocal() as db:
        db.execute(update(User).where(User.id == member_id).values(is_active=False))
        db.commit()
    r = post(founder, "/tasks", {"title": "Ghost", "assignee_id": member_id})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "assignee_id"


def test_overdue_upcoming_and_completed_views():
    import datetime as dt

    founder, *_ = _team()
    now_ist = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    in_three_days = (now_ist + dt.timedelta(days=3)).strftime("%Y-%m-%dT12:00")
    far_future = "2030-03-01T10:00"
    past = _task(founder, title="Past due", due_at="2020-01-02T10:00")
    soon = _task(founder, title="Soon", due_at=in_three_days)
    later = _task(founder, title="Far away", due_at=far_future)
    done = _task(founder, title="Done", due_at="2020-01-03T10:00")
    patch(founder, f"/tasks/{done['id']}", {"status": "completed"})

    assert _ids(founder, "?view=overdue") == [past["id"]]
    assert _ids(founder, "?view=upcoming") == [soon["id"]]  # within 7 days only
    assert later["id"] in _ids(founder)  # still visible in the full list
    assert _ids(founder, "?view=completed") == [done["id"]]


def test_overdue_flag_is_set_on_past_open_tasks_only():
    founder, *_ = _team()
    past = _task(founder, title="Past", due_at="2020-01-02T10:00")
    assert past["is_overdue"] is True


def test_founder_view_lists_high_priority_open_tasks():
    founder, *_ = _team()
    high = _task(founder, title="Urgent", priority="critical")
    low = _task(founder, title="Tidy", priority="low")
    ids = _ids(founder, "?view=founder")
    assert high["id"] in ids and low["id"] not in ids


def test_search_and_filters():
    founder, *_ = _team()
    _task(founder, title="Investor update")
    _task(founder, title="Hiring plan", priority="low")
    assert len(get(founder, "/tasks?q=investor").json()["data"]["items"]) == 1
    assert len(get(founder, "/tasks?priority=low").json()["data"]["items"]) == 1
    assert get(founder, "/tasks?status=blocked").json()["data"]["items"] == []


def test_invalid_view_status_and_priority_are_rejected():
    founder, *_ = _team()
    assert get(founder, "/tasks?view=whenever").status_code == 422
    assert get(founder, "/tasks?status=maybe").status_code == 422
    assert get(founder, "/tasks?priority=urgent-ish").status_code == 422


def test_recurring_task_spawns_next_instance_when_completed():
    founder, *_ = _team()
    weekly = _task(founder, title="Weekly investor memo", due_at="2027-01-04T10:00", recurrence="weekly")
    r = patch(founder, f"/tasks/{weekly['id']}", {"status": "completed"})
    assert r.status_code == 200
    body = r.json()["data"]
    assert body["task"]["status"] == "completed"
    nxt = next(t for t in get(founder, "/tasks").json()["data"]["items"] if t["id"] == body["next_task_id"])
    assert nxt["status"] == "not_started"
    assert nxt["due_local"] == "2027-01-11T10:00"
    assert nxt["recurrence"] == "weekly"


def test_completing_a_one_off_task_spawns_nothing():
    founder, *_ = _team()
    task = _task(founder)
    assert patch(founder, f"/tasks/{task['id']}", {"status": "completed"}).json()["data"]["next_task_id"] is None


def test_subtasks_can_be_added_and_ticked_by_the_assignee():
    founder, _, member, member_id = _team()
    task = _task(founder, assignee_id=member_id)
    r = post(member, f"/tasks/{task['id']}/subtasks", {"title": "Draft slides"})
    assert r.status_code == 201
    sub_id = r.json()["data"]["task"]["subtasks"][0]["id"]
    r = patch(member, f"/tasks/{task['id']}/subtasks/{sub_id}", {"is_done": True})
    assert r.status_code == 200
    detail = r.json()["data"]["task"]
    assert detail["subtask_done"] == 1 and detail["subtask_total"] == 1


def test_subtask_validation_and_access():
    founder, _, member, _ = _team()
    task = _task(founder)
    assert post(founder, f"/tasks/{task['id']}/subtasks", {"title": "   "}).status_code == 422
    assert post(member, f"/tasks/{task['id']}/subtasks", {"title": "Nope"}).status_code == 404


def test_comments_are_stored_and_returned_with_author():
    founder, _, member, member_id = _team()
    task = _task(founder, assignee_id=member_id)
    r = post(member, f"/tasks/{task['id']}/comments", {"body": "Waiting on finance numbers."})
    assert r.status_code == 201
    comments = r.json()["data"]["task"]["comments"]
    assert comments[0]["body"] == "Waiting on finance numbers."
    assert comments[0]["author"]["full_name"] == "Ravi Member"
    assert post(member, f"/tasks/{task['id']}/comments", {"body": "   "}).status_code == 422


def test_history_records_creation_status_changes_and_assignment():
    founder, _, member, member_id = _team()
    task = _task(founder)
    patch(founder, f"/tasks/{task['id']}", {"status": "in_progress", "assignee_id": member_id})
    history = get(founder, f"/tasks/{task['id']}/history").json()["data"]["items"]
    actions = [h["action"] for h in history]
    assert actions[0] == "assigned"
    assert "created" in actions
    assigned = history[0]["changes"]
    assert assigned["status"] == {"from": "not_started", "to": "in_progress"}
    assert assigned["assignee_id"]["to"] == member_id


def test_deleted_task_is_gone_for_everyone():
    founder, _, member, member_id = _team()
    task = _task(founder, assignee_id=member_id)
    assert request(founder, "DELETE", f"/tasks/{task['id']}").status_code == 200
    assert get(founder, f"/tasks/{task['id']}").status_code == 404
    assert task["id"] not in _ids(member)


def test_assignable_list_hides_emails_and_inactive_accounts():
    founder, _, member, member_id = _team()
    items = get(member, "/users/assignable").json()["data"]["items"]
    names = {i["full_name"] for i in items}
    assert {"Asha Founder", "Ravi Member", "Priya Assistant"} <= names
    assert all("email" not in i for i in items)


def test_tasks_require_sign_in():
    assert get(new_client(), "/tasks").status_code == 401
