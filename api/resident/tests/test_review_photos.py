"""Optional photo links on reviews."""

import psycopg
import pytest

from .conftest import EVAN, MAYA, as_user

PHOTO = "https://example.com/bars.jpg"


def post(client, body, user=MAYA, gym_id=1):
    return client.post(f"/api/gyms/{gym_id}/reviews", json=body, headers=as_user(user))


def test_review_with_photo_is_listed_with_it(client):
    created = post(client, {"rating": 4, "comment": "New grips.", "photo_url": f"  {PHOTO} "})
    assert created.status_code == 201
    assert created.json()["photo_url"] == PHOTO
    listed = client.get("/api/gyms/1/reviews", headers=as_user(EVAN)).json()
    assert listed[0]["review_id"] == created.json()["review_id"]
    assert listed[0]["photo_url"] == PHOTO


def test_photo_is_optional(client):
    without = post(client, {"rating": 5})
    blank = post(client, {"rating": 5, "photo_url": "   "}, gym_id=2)
    explicit_null = post(client, {"rating": 5, "photo_url": None}, gym_id=3)
    for response in (without, blank, explicit_null):
        assert response.status_code == 201
        assert response.json()["photo_url"] is None


def test_seeded_reviews_have_no_photo(client):
    assert all(r["photo_url"] is None for r in client.get("/api/gyms/1/reviews").json())


@pytest.mark.parametrize("link", [
    "javascript:alert(1)",
    "data:image/png;base64,AAAA",
    "/uploads/me.jpg",
    "example.com/bars.jpg",
    "ftp://example.com/bars.jpg",
    "http://example.com/bars.jpg",
    "https:example.com/bars.jpg",
    "https://:443/bars.jpg",
    "https://user:secret@example.com/bars.jpg",
    "https://example.com/a\x00b.jpg",
    "ht\ttps://example.com/bars.jpg",
    "\x01https://example.com/bars.jpg",
    "https://exa mple.com/bars.jpg",
    "https://[::1/bars.jpg",
    "https://example.com/" + "a" * 2048,
])
def test_unsafe_or_invalid_links_are_rejected(client, link):
    before = client.get("/api/gyms/1/reviews").json()
    assert post(client, {"rating": 3, "photo_url": link}).status_code == 422
    assert client.get("/api/gyms/1/reviews").json() == before


def test_uppercase_scheme_is_accepted(client):
    assert post(client, {"rating": 4, "photo_url": "HTTPS://example.com/a.jpg"}).status_code == 201


def test_nul_in_comment_is_422_not_500(client):
    assert post(client, {"rating": 4, "comment": "bad\x00byte"}).status_code == 422


def test_review_is_committed_when_the_response_arrives(client, db_url):
    review_id = post(client, {"rating": 4, "photo_url": PHOTO}).json()["review_id"]
    with psycopg.connect(db_url) as other:
        row = other.execute("SELECT photo_url FROM reviews WHERE review_id = %s",
                            (review_id,)).fetchone()
    assert row == (PHOTO,)
