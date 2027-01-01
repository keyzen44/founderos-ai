"""A team member cannot read, change or delete records the founder created.

Each module is checked with the same three operations. Anything other than a
refusal (403) or "not found" (404) is a failure: it would mean the record leaked
or could be changed by someone without the right permission.
"""

import pytest

from tests.helpers import STRONG_PASSWORD, delete as delete_req, get, login, new_client, patch, post, register


def _team_and_founder():
    founder = new_client()
    register(founder, "founder@example.com", name="Asha Founder")
    member = new_client()
    register(member, "member@example.com", name="Ravi Member")
    login(member, "member@example.com", STRONG_PASSWORD)
    return founder, member


def _tracker_template(founder):
    items = get(founder, "/trackers/catalogue").json()["data"]
    templates = items.get("templates") if isinstance(items, dict) else items
    return templates[0]["key"]


def _create_cases(founder):
    return {
        "tasks": ("/tasks", {"title": "Founder-only task"}, "title"),
        "stakeholders": ("/stakeholders", {"name": "Priya Partner"}, "name"),
        "meetings": ("/meetings", {"title": "Board prep", "status": "scheduled"}, "title"),
        "documents": ("/documents", {"title": "Private memo", "doc_type": "memo", "visibility": "private", "content": "Secret"}, "title"),
        "presentations": ("/presentations", {"title": "Investor deck"}, "title"),
        "research": ("/research", {"title": "Market scan", "query": "market size"}, "title"),
        "calendar": ("/calendar/events", {"title": "Founder focus", "starts_at": "2027-03-01T09:00", "ends_at": "2027-03-01T10:00", "timezone": "Europe/Amsterdam"}, "title"),
        "trackers": ("/trackers", {"name": "Hiring plan", "template_key": _tracker_template(founder)}, "name"),
    }


@pytest.fixture()
def founder_records():
    founder, member = _team_and_founder()
    records = {}
    for module, (path, body, _field) in _create_cases(founder).items():
        r = post(founder, path, body)
        assert r.status_code in (200, 201), f"founder could not create {module}: {r.status_code} {r.text[:200]}"
        data = r.json()["data"]
        item = next(v for v in data.values() if isinstance(v, dict) and "id" in v)
        records[module] = (path, item["id"], _field)
    return founder, member, records


# Modules where the team role can read records by design (calendar:read is in the team permission set).
SHARED_FOR_READ = {"calendar"}


def _allowed(status):
    return status in (403, 404)


@pytest.mark.parametrize("module", ["tasks", "stakeholders", "meetings", "documents", "presentations", "research", "calendar", "trackers"])
def test_team_member_cannot_read_change_or_delete_founder_record(founder_records, module):
    _founder, member, records = founder_records
    path, record_id, field = records[module]
    url = f"{path}/{record_id}"

    read = get(member, url)
    if module in SHARED_FOR_READ:
        # The team role is granted calendar:read on purpose (shared team calendar). Changes stay refused.
        assert read.status_code == 200, f"GET {url} returned {read.status_code}"
    else:
        assert _allowed(read.status_code), f"GET {url} returned {read.status_code}"

    changed = patch(member, url, {field: "changed by team member"})
    assert _allowed(changed.status_code), f"PATCH {url} returned {changed.status_code}"

    removed = delete_req(member, url)
    assert _allowed(removed.status_code), f"DELETE {url} returned {removed.status_code}"


def test_founder_record_is_unchanged_after_team_attempts(founder_records):
    founder, member, records = founder_records
    path, record_id, _ = records["tasks"]
    patch(member, f"{path}/{record_id}", {"title": "hijacked"})
    delete_req(member, f"{path}/{record_id}")
    r = get(founder, f"{path}/{record_id}")
    assert r.status_code == 200
    assert r.json()["data"]["task"]["title"] == "Founder-only task"
