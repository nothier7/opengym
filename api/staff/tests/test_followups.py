"""Seat 4 follow-ups: withdrawn requests, resolution notes and review moderation.

Seed: request 1 is Maya's, open at gym 1 (NYC, municipality 1); request 2 is
Evan's, open at gym 2 (Troy, municipality 2). Review 1 is Evan's at gym 1 and
review 2 is Evan's at gym 2. User 3 (Sam) is NYC staff.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

QUEUE = "/api/staff/maintenance-requests"
REVIEWS = "/api/staff/reviews"
TROY_STAFF = 10


def resolve(client, request_id, **body):
    return client.post(f"{QUEUE}/{request_id}/resolve", json=body or None)


@pytest.fixture
def troy_staff(db):
    db.execute(
        """INSERT INTO users (user_id, municipality_id, first_name, last_name, email, password_hash, role)
           VALUES (%s, 2, 'Tara', 'Quinn', 'tara.quinn@example.test', 'x', 'staff')""",
        (TROY_STAFF,),
    )
    db.commit()
    return (TROY_STAFF, "staff", 2)


@pytest.fixture
def public(isolated_schema):
    """The integrated app, for the public review list and gym ratings."""
    from api.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def resident(isolated_schema, monkeypatch):
    """Seat 3's dev app, which signs residents in with a header."""
    monkeypatch.setenv("OPENGYM_DEV_AUTH", "1")
    from api.resident.dev_app import app

    with TestClient(app) as test_client:
        yield lambda user_id: {"X-Dev-User-Id": str(user_id)}, test_client


# ---------- Withdrawn requests ----------


def withdraw(db, request_id, user_id):
    db.execute("CALL withdraw_maintenance_request(%s, %s)", (request_id, user_id))
    db.commit()


SCHEDULE = f"{QUEUE}/1/schedule"
TEAM = "/api/staff/assignees"


def test_schedule_and_clear(client, troy_staff, resident):
    team = client.get(TEAM).json()
    assert [person["user_id"] for person in team] == [3]
    due = datetime.now(timezone(timedelta(hours=-5))) + timedelta(days=2)
    changes = {"assigned_to_user_id": 3, "due_at": due.isoformat()}
    saved = client.patch(SCHEDULE, json=changes)
    assert saved.status_code == 200
    assert saved.json()["assignee_name"] == team[0]["name"]
    assert datetime.fromisoformat(saved.json()["due_at"]) == due
    headers, app = resident
    reports = app.get("/api/me/maintenance-requests", headers=headers(1)).json()
    report = next(r for r in reports if r["request_id"] == 1)
    assert datetime.fromisoformat(report["due_at"]) == due
    assert "assignee_name" not in report and "assigned_to_user_id" not in report
    assert client.patch(SCHEDULE, json={"due_at": None}).json()["assigned_to_user_id"] == 3
    client.patch(SCHEDULE, json={"assigned_to_user_id": None})
    row = client.get(QUEUE).json()[0]
    assert row["assignee_name"] is None and row["due_at"] is None


def test_schedule_scoping(client, sign_in_as, troy_staff):
    assert client.patch(f"{QUEUE}/2/schedule", json={"assigned_to_user_id": 3}).status_code == 404
    for invalid in (1, TROY_STAFF, 999):
        changes = {"assigned_to_user_id": invalid, "due_at": "2099-01-01T10:00:00Z"}
        assert client.patch(SCHEDULE, json=changes).status_code == 422
        assert client.get(QUEUE).json()[0]["due_at"] is None
    sign_in_as(1, "resident", None)
    assert client.get(TEAM).status_code == 403
    assert client.patch(SCHEDULE, json={"assigned_to_user_id": 3}).status_code == 403


@pytest.mark.parametrize("changes", [{}, {"due_at": "2099-01-01T12:00"},
                                    {"due_at": "2020-01-01T12:00Z"}, {"status": "resolved"}])
def test_invalid_schedule(client, changes):
    assert client.patch(SCHEDULE, json=changes).status_code == 422


@pytest.mark.parametrize("close", ["resolve", "withdraw"])
def test_closed_schedule(client, db, close):
    if close == "resolve":
        assert resolve(client, 1).status_code == 200
    else:
        withdraw(db, 1, 1)
    assert client.patch(SCHEDULE, json={"assigned_to_user_id": 3}).status_code == 409


def test_queue_still_loads_with_a_withdrawn_request(client, db):
    withdraw(db, 1, 1)
    response = client.get(QUEUE)
    assert response.status_code == 200
    [row] = response.json()
    assert row["status"] == "withdrawn" and row["withdrawn_at"] is not None
    assert [r["request_id"] for r in client.get(QUEUE, params={"status": "withdrawn"}).json()] == [1]
    assert client.get(QUEUE, params={"status": "open"}).json() == []
    assert client.get(f"{QUEUE}/summary").json() == {"open": 0, "resolved": 0, "withdrawn": 1}


def test_withdrawn_request_cannot_be_resolved(client, db):
    withdraw(db, 1, 1)
    response = resolve(client, 1)
    assert response.status_code == 409
    assert "withdrew" in response.json()["detail"]
    assert db.execute("SELECT status FROM maintenance_requests WHERE request_id = 1").fetchone() == ("withdrawn",)


# ---------- Resolution notes ----------


def test_resolution_note_is_saved_and_shown_to_the_resident(client, db, resident):
    response = resolve(client, 1, resolution_note="  Tightened both bolts on the left bar.  ")
    assert response.status_code == 200
    assert response.json()["resolution_note"] == "Tightened both bolts on the left bar."
    queue = client.get(QUEUE).json()
    assert queue[0]["resolution_note"] == "Tightened both bolts on the left bar."

    as_user, resident_client = resident
    [mine] = resident_client.get("/api/me/maintenance-requests", headers=as_user(1)).json()
    assert (mine["status"], mine["resolution_note"]) == ("resolved", "Tightened both bolts on the left bar.")


def test_note_and_condition_are_saved_together(client, db):
    response = resolve(client, 1, resolution_note="Replaced the grip.", condition_status="good")
    assert response.status_code == 200
    assert (response.json()["resolution_note"], response.json()["condition_status"]) == (
        "Replaced the grip.", "good",
    )


def test_blank_or_missing_note_stores_nothing(client, db):
    assert resolve(client, 1, resolution_note="   ").json()["resolution_note"] is None
    assert db.execute("SELECT resolution_note FROM maintenance_requests WHERE request_id = 1").fetchone() == (None,)


def test_invalid_note_is_rejected_and_nothing_changes(client, db):
    assert resolve(client, 1, resolution_note="x" * 1001).status_code == 422
    assert resolve(client, 1, resolution_note="bad\x00note").status_code == 422
    assert db.execute("SELECT status FROM maintenance_requests WHERE request_id = 1").fetchone() == ("open",)


def test_note_cannot_reach_another_municipality(client, db):
    assert resolve(client, 2, resolution_note="Not ours").status_code == 404
    assert db.execute(
        "SELECT status, resolution_note FROM maintenance_requests WHERE request_id = 2"
    ).fetchone() == ("open", None)


# ---------- Review moderation ----------


def visible_review_ids(public, gym_id):
    return [r["review_id"] for r in public.get(f"/api/gyms/{gym_id}/reviews").json()]


def gym_rating(public, gym_id):
    gym = next(g for g in public.get("/api/gyms").json() if g["gym_id"] == gym_id)
    return gym["average_rating"], gym["review_count"]


def test_staff_list_only_own_municipality_reviews(client):
    rows = client.get(REVIEWS).json()
    assert [r["review_id"] for r in rows] == [1]
    assert rows[0]["reviewer_name"] == "Evan R." and rows[0]["hidden_at"] is None


def test_hide_removes_review_from_public_list_and_rating(client, public, db):
    assert visible_review_ids(public, 1) == [1]
    assert gym_rating(public, 1) == (4.0, 1)

    response = client.post(f"{REVIEWS}/1/hide")
    assert response.status_code == 200
    body = response.json()
    assert body["hidden_at"] is not None and body["hidden_by_name"] == "Sam P."
    assert db.execute("SELECT hidden_by FROM reviews WHERE review_id = 1").fetchone() == (3,)

    assert visible_review_ids(public, 1) == []
    assert gym_rating(public, 1) == (None, 0)
    # Staff still see it, marked hidden.
    assert [r["review_id"] for r in client.get(REVIEWS, params={"visibility": "hidden"}).json()] == [1]
    assert client.get(REVIEWS, params={"visibility": "visible"}).json() == []


def test_unhide_restores_review(client, public):
    assert client.post(f"{REVIEWS}/1/hide").status_code == 200
    response = client.post(f"{REVIEWS}/1/unhide")
    assert response.status_code == 200
    assert response.json()["hidden_at"] is None and response.json()["hidden_by_name"] is None
    assert visible_review_ids(public, 1) == [1]
    assert gym_rating(public, 1) == (4.0, 1)


def test_hide_and_unhide_twice_conflict(client):
    assert client.post(f"{REVIEWS}/1/unhide").status_code == 409
    assert client.post(f"{REVIEWS}/1/hide").status_code == 200
    assert client.post(f"{REVIEWS}/1/hide").status_code == 409


def test_other_municipality_review_is_404_and_unchanged(client, db, public):
    assert client.post(f"{REVIEWS}/2/hide").status_code == 404
    assert client.post(f"{REVIEWS}/999/hide").status_code == 404
    assert db.execute("SELECT hidden_at FROM reviews WHERE review_id = 2").fetchone() == (None,)
    assert visible_review_ids(public, 2) == [2]


def test_troy_staff_moderate_only_troy(client, sign_in_as, troy_staff):
    sign_in_as(*troy_staff)
    assert [r["review_id"] for r in client.get(REVIEWS).json()] == [2]
    assert client.post(f"{REVIEWS}/1/hide").status_code == 404
    assert client.post(f"{REVIEWS}/2/hide").json()["hidden_by_name"] == "Tara Q."


def test_residents_cannot_moderate(client, sign_in_as, db):
    sign_in_as(1, "resident", None)
    assert client.get(REVIEWS).status_code == 403
    assert client.post(f"{REVIEWS}/1/hide").status_code == 403
    assert db.execute("SELECT hidden_at FROM reviews WHERE review_id = 1").fetchone() == (None,)
