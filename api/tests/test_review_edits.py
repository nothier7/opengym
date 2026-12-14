"""Editing and deleting a review through the integrated app with real tokens.
The gym list's rating and count follow the change."""
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app

DOMAIN = "@review-edits.test"


@pytest.fixture
def client(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url.startswith(("postgresql://postgres:@/postgres?host=/tmp/og-",
                           "postgresql://postgres:@/postgres?host=/private/tmp/og-")):
        pytest.skip("Use bash rehearse.sh --test")
    monkeypatch.setenv("DATABASE_URL", url)

    def clean():
        with psycopg.connect(url) as conn:
            conn.execute("""DELETE FROM reviews WHERE user_id IN
                            (SELECT user_id FROM users WHERE email LIKE %s)""", ("%" + DOMAIN,))
            conn.execute("DELETE FROM users WHERE email LIKE %s", ("%" + DOMAIN,))

    clean()
    yield TestClient(app)
    clean()


def resident(client, name):
    response = client.post("/api/auth/register", json={
        "first_name": name, "last_name": "Tester", "email": name + DOMAIN, "password": "long enough pw"})
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def troy(client):
    return next(g for g in client.get("/api/gyms").json() if g["gym_id"] == 2)


def test_rating_and_count_follow_edits_and_deletes(client):
    before = troy(client)
    rosa = resident(client, "rosa")
    created = client.post("/api/gyms/2/reviews", json={"rating": 5}, headers=rosa).json()
    assert troy(client)["review_count"] == before["review_count"] + 1

    edited = client.put(f"/api/reviews/{created['review_id']}", json={"rating": 1, "comment": "Changed my mind"},
                        headers=rosa)
    assert edited.status_code == 200
    expected = (float(before["average_rating"]) * before["review_count"] + 1) / (before["review_count"] + 1)
    assert float(troy(client)["average_rating"]) == pytest.approx(expected, abs=0.01)

    assert client.delete(f"/api/reviews/{created['review_id']}", headers=rosa).status_code == 204
    after = troy(client)
    assert (after["review_count"], after["average_rating"]) == (before["review_count"], before["average_rating"])


def test_another_new_resident_cannot_touch_it(client):
    rosa, theo = resident(client, "rosa"), resident(client, "theo")
    created = client.post("/api/gyms/2/reviews", json={"rating": 4}, headers=rosa).json()
    assert client.put(f"/api/reviews/{created['review_id']}", json={"rating": 1}, headers=theo).status_code == 404
    assert client.delete(f"/api/reviews/{created['review_id']}", headers=theo).status_code == 404
    listed = {r["review_id"]: r for r in client.get("/api/gyms/2/reviews").json()}
    assert listed[created["review_id"]]["rating"] == 4


def test_expired_or_forged_token_is_refused(client):
    assert client.delete("/api/reviews/1", headers={"Authorization": "Bearer forged"}).status_code == 401
