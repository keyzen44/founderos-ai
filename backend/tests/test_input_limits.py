"""Input limits on approvals and AI proposals."""

from tests.helpers import error_code, post, register


def _founder(client):
    register(client, "founder@example.com", name="Founder")


def test_approval_target_id_must_be_positive(client):
    _founder(client)
    r = post(client, "/approvals", {"approval_type": "document", "title": "Release", "target_type": "document", "target_id": 0})
    assert r.status_code == 422


def test_approval_change_value_is_length_limited(client):
    _founder(client)
    r = post(client, "/approvals", {"approval_type": "meeting_change", "title": "Move", "target_type": "meeting",
                                    "target_id": 1, "changes": {"location": "x" * 501}})
    assert r.status_code == 422


def test_ai_proposal_payload_size_is_limited(client):
    _founder(client)
    r = post(client, "/ai/proposals", {"action": "create_task", "payload": {"title": "x" * 20_000}})
    assert r.status_code == 422
    assert error_code(r) == "VALIDATION_ERROR"
