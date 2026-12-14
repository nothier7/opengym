"""Residents edit and delete their own reviews, and only their own."""

import pytest

from .conftest import EVAN, MAYA, SAM_STAFF, as_user

EVANS_SEEDED_REVIEW = 1  # gym 1, rating 4
EVANS_TROY_REVIEW = 2  # gym 2


def reviews(client, gym_id=1):
    return {r["review_id"]: r for r in client.get(f"/api/gyms/{gym_id}/reviews").json()}


def put(client, review_id, body, user=EVAN):
    return client.put(f"/api/reviews/{review_id}", json=body, headers=as_user(user))


def delete(client, review_id, user=EVAN):
    return client.delete(f"/api/reviews/{review_id}", headers=as_user(user))


def test_author_edits_rating_comment_and_photo(client):
    before = reviews(client)[EVANS_SEEDED_REVIEW]
    response = put(client, EVANS_SEEDED_REVIEW,
                   {"rating": 2, "comment": "  Bars got wobbly. ", "photo_url": "https://example.com/b.jpg"})
    assert response.status_code == 200
    body = response.json()
    assert (body["rating"], body["comment"], body["photo_url"]) == (2, "Bars got wobbly.", "https://example.com/b.jpg")
    assert body["reviewer_name"] == "Evan R."
    # The review keeps its identity and original date; the list shows the change.
    listed = reviews(client)[EVANS_SEEDED_REVIEW]
    assert listed == body
    assert (listed["created_at"], listed["user_id"]) == (before["created_at"], before["user_id"])


def test_edit_can_remove_the_photo(client):
    put(client, EVANS_SEEDED_REVIEW, {"rating": 4, "photo_url": "https://example.com/b.jpg"})
    assert put(client, EVANS_SEEDED_REVIEW, {"rating": 4, "photo_url": None}).json()["photo_url"] is None


def test_author_deletes_review(client):
    assert delete(client, EVANS_SEEDED_REVIEW).status_code == 204
    assert EVANS_SEEDED_REVIEW not in reviews(client)
    # Deleting again: it's gone.
    assert delete(client, EVANS_SEEDED_REVIEW).status_code == 404


def test_other_resident_cannot_edit_or_delete(client):
    before = reviews(client)[EVANS_SEEDED_REVIEW]
    assert put(client, EVANS_SEEDED_REVIEW, {"rating": 1}, user=MAYA).status_code == 404
    assert delete(client, EVANS_SEEDED_REVIEW, user=MAYA).status_code == 404
    assert reviews(client)[EVANS_SEEDED_REVIEW] == before


def test_missing_and_foreign_reviews_look_the_same(client):
    foreign = put(client, EVANS_TROY_REVIEW, {"rating": 1}, user=MAYA)
    missing = put(client, 9999, {"rating": 1})
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


def test_staff_cannot_edit_or_delete(client):
    assert put(client, EVANS_SEEDED_REVIEW, {"rating": 1}, user=SAM_STAFF).status_code == 403
    assert delete(client, EVANS_SEEDED_REVIEW, user=SAM_STAFF).status_code == 403


def test_signed_out_cannot_edit_or_delete(client):
    assert client.put(f"/api/reviews/{EVANS_SEEDED_REVIEW}", json={"rating": 1}).status_code == 401
    assert client.delete(f"/api/reviews/{EVANS_SEEDED_REVIEW}").status_code == 401


@pytest.mark.parametrize("body", [
    {},  # rating is required: an edit replaces the whole review
    {"rating": 0},
    {"rating": 6},
    {"rating": 3, "comment": "x" * 1001},
    {"rating": 3, "photo_url": "javascript:alert(1)"},
    {"rating": 3, "comment": "bad\x00byte"},
])
def test_invalid_edits_are_refused_and_change_nothing(client, body):
    before = reviews(client)[EVANS_SEEDED_REVIEW]
    assert put(client, EVANS_SEEDED_REVIEW, body).status_code == 422
    assert reviews(client)[EVANS_SEEDED_REVIEW] == before


def test_review_ids_must_be_integers(client):
    assert put(client, "abc", {"rating": 3}).status_code == 422
    assert delete(client, "abc").status_code == 422
