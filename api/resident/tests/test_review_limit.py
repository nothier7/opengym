"""The optional limit on the public reviews list, used by the gym details preview."""

import pytest

from .conftest import MAYA, as_user


def post(client, rating, user=MAYA, gym_id=1):
    response = client.post(f"/api/gyms/{gym_id}/reviews", json={"rating": rating}, headers=as_user(user))
    assert response.status_code == 201
    return response.json()["review_id"]


def test_limit_returns_the_newest_reviews_in_order(client, sql):
    sql("""INSERT INTO users (user_id, municipality_id, first_name, last_name, email, password_hash, role)
           VALUES (4, NULL, 'Nia', 'Test', 'nia@example.com', 'test-hash', 'resident')""")
    first = post(client, 5)
    second = post(client, 4, user=4)
    newest = [second, first]
    everything = client.get("/api/gyms/1/reviews").json()
    limited = client.get("/api/gyms/1/reviews?limit=2").json()
    assert [r["review_id"] for r in limited] == newest[:2]
    assert limited == everything[:2]


def test_no_limit_returns_every_review(client):
    post(client, 5)
    assert len(client.get("/api/gyms/1/reviews").json()) == 2  # the seeded one and the new one


def test_limit_larger_than_the_list_returns_everything(client):
    assert len(client.get("/api/gyms/1/reviews?limit=50").json()) == 1


def test_resident_cannot_review_same_gym_twice(client):
    assert post(client, 5)
    duplicate = client.post("/api/gyms/1/reviews", json={"rating": 4}, headers=as_user(MAYA))
    assert duplicate.status_code == 409


@pytest.mark.parametrize("bad", ["0", "-1", "51", "three"])
def test_out_of_range_limit_is_refused(client, bad):
    assert client.get(f"/api/gyms/1/reviews?limit={bad}").status_code == 422


def test_limit_on_a_missing_gym_is_still_404(client):
    assert client.get("/api/gyms/9999/reviews?limit=3").status_code == 404
