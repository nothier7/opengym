"""Seat 3 follow-ups on migration 005: the edited mark, one review per gym,
hidden reviews, photos on reports and withdrawing a report.

Seed: Evan (2) wrote review 1 at gym 1 and review 2 at gym 2. Maya (1) reported
request 1 (open, gym 1); Evan reported request 2 (open, gym 2). Sam (3) is NYC
staff, the municipality of gym 1.
"""

import pytest

from .conftest import EVAN, MAYA, SAM_STAFF, as_user

PHOTO = "https://example.com/broken-bar.jpg"


def reviews(client, gym_id=1):
    response = client.get(f"/api/gyms/{gym_id}/reviews")
    assert response.status_code == 200
    return response.json()


def my_requests(client, user=MAYA):
    return {r["request_id"]: r for r in client.get("/api/me/maintenance-requests", headers=as_user(user)).json()}


def report(client, body, user=MAYA):
    return client.post("/api/maintenance-requests", json=body, headers=as_user(user))


# ---------- "Edited" mark ----------


def test_new_review_is_not_marked_edited(client):
    created = client.post("/api/gyms/1/reviews", json={"rating": 5}, headers=as_user(MAYA)).json()
    assert created["updated_at"] is None
    assert all(r["updated_at"] is None for r in reviews(client))


def test_editing_a_review_sets_updated_at(client):
    review_id = client.post("/api/gyms/1/reviews", json={"rating": 3}, headers=as_user(MAYA)).json()["review_id"]
    edited = client.put(f"/api/reviews/{review_id}", json={"rating": 4, "comment": "Fixed now."},
                        headers=as_user(MAYA)).json()
    assert edited["updated_at"] is not None
    assert edited["updated_at"] >= edited["created_at"]
    listed = {r["review_id"]: r for r in reviews(client)}
    assert listed[review_id]["updated_at"] == edited["updated_at"]


# ---------- One review per gym ----------


def test_second_review_for_the_same_gym_is_409_and_keeps_the_first(client):
    first = client.post("/api/gyms/1/reviews", json={"rating": 5, "comment": "First"}, headers=as_user(MAYA))
    again = client.post("/api/gyms/1/reviews", json={"rating": 1, "comment": "Second"}, headers=as_user(MAYA))
    assert first.status_code == 201
    assert again.status_code == 409
    assert "Edit your existing review" in again.json()["detail"]
    mine = [r for r in reviews(client) if r["user_id"] == MAYA]
    assert [(r["rating"], r["comment"]) for r in mine] == [(5, "First")]


def test_one_review_per_gym_still_allows_other_gyms(client):
    for gym_id in (1, 2, 3):
        assert client.post(f"/api/gyms/{gym_id}/reviews", json={"rating": 4}, headers=as_user(MAYA)).status_code == 201


# ---------- Hidden reviews ----------


def test_hidden_review_leaves_the_public_list(client, sql):
    assert [r["review_id"] for r in reviews(client)] == [1]
    sql("UPDATE reviews SET hidden_at = now(), hidden_by = %s WHERE review_id = 1", (SAM_STAFF,))
    assert reviews(client) == []
    assert reviews(client, gym_id=2)[0]["review_id"] == 2  # other gyms unaffected


# ---------- Photos on reports ----------


def test_report_with_photo_keeps_it(client):
    created = report(client, {"gym_id": 1, "equipment_type_id": 3, "description": "Bench is cracked.",
                              "photo_url": f" {PHOTO} "})
    assert created.status_code == 201, created.text
    assert created.json()["photo_url"] == PHOTO
    assert my_requests(client)[created.json()["request_id"]]["photo_url"] == PHOTO


def test_report_photo_is_optional(client):
    created = report(client, {"gym_id": 1, "equipment_type_id": 3, "description": "Loose bolt."})
    assert created.status_code == 201
    assert created.json()["photo_url"] is None
    assert my_requests(client)[1]["photo_url"] is None  # seeded report


@pytest.mark.parametrize("bad", ["javascript:alert(1)", "http://example.com/a.jpg", "/uploads/a.jpg",
                                 "https://user:pw@example.com/a.jpg", "https://" + "a" * 2050 + ".com"])
def test_unsafe_report_photo_is_refused_and_nothing_saved(client, bad):
    before = len(my_requests(client))
    response = report(client, {"gym_id": 1, "equipment_type_id": 3, "description": "Broken.", "photo_url": bad})
    assert response.status_code == 422
    assert len(my_requests(client)) == before


# ---------- Withdrawing a report ----------


def withdraw(client, request_id, user=MAYA):
    return client.post(f"/api/maintenance-requests/{request_id}/withdraw", headers=as_user(user))


def test_resident_withdraws_own_open_report(client):
    response = withdraw(client, 1)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "withdrawn"
    assert body["withdrawn_at"] is not None and body["resolved_at"] is None
    assert my_requests(client)[1]["status"] == "withdrawn"


def test_withdrawing_twice_is_409(client):
    withdraw(client, 1)
    again = withdraw(client, 1)
    assert again.status_code == 409
    assert "withdrawn" in again.json()["detail"]


def test_resolved_report_cannot_be_withdrawn(client, sql):
    sql("CALL resolve_maintenance_request(1, 1)")
    response = withdraw(client, 1)
    assert response.status_code == 409
    assert my_requests(client)[1]["status"] == "resolved"


@pytest.mark.parametrize("request_id", [2, 9999])  # Evan's report, and one that doesn't exist
def test_someone_elses_or_missing_report_is_404(client, request_id):
    response = withdraw(client, request_id)
    assert response.status_code == 404
    assert my_requests(client, EVAN)[2]["status"] == "open"


def test_staff_and_anonymous_cannot_withdraw(client):
    assert withdraw(client, 1, user=SAM_STAFF).status_code == 403
    assert client.post("/api/maintenance-requests/1/withdraw").status_code == 401
    assert my_requests(client)[1]["status"] == "open"
