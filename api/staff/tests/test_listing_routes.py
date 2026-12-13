"""Staff gym listings: register a gym and edit it, own municipality only.

Seed: gym 1 belongs to municipality 1 (NYC), gym 2 to municipality 2 (Troy).
User 3 is NYC staff. The seed reload restores gyms 1 and 2 but cannot delete
gyms these tests add, so the fixture below removes them.
"""

import pytest

GYMS = "/api/staff/gyms"
TROY = (99, "staff", 2)
NEW_GYM = {
    "name": "  Astoria Park Fitness Area ",
    "address": "19 St & Ditmars Blvd, Astoria, NY 11105",
    "latitude": 40.779,
    "longitude": -73.9227,
    "accessibility_info": "Step-free entrance from 19 St.",
    "photo_url": "https://example.com/astoria.jpg",
}


def gym_row(db, gym_id):
    return db.execute(
        """SELECT municipality_id, name, address, latitude::float, longitude::float,
                  accessibility_info, photo_url
             FROM gyms WHERE gym_id = %s""",
        (gym_id,),
    ).fetchone()


@pytest.fixture(autouse=True)
def remove_added_gyms(db):
    def clean():
        db.execute("DELETE FROM gyms WHERE gym_id > 2")
        db.commit()

    clean()
    yield
    clean()


def test_register_gym_in_own_municipality(client, db):
    response = client.post(GYMS, json=NEW_GYM)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Astoria Park Fitness Area"
    assert (body["latitude"], body["longitude"]) == (40.779, -73.9227)
    municipality, *_ = gym_row(db, body["gym_id"])
    assert municipality == 1
    listed = {g["gym_id"]: g for g in client.get(GYMS).json()}
    assert listed[body["gym_id"]]["photo_url"] == NEW_GYM["photo_url"]
    assert listed[body["gym_id"]]["equipment"] == []


def test_register_refuses_a_municipality_in_the_request(client, db):
    response = client.post(GYMS, json={**NEW_GYM, "municipality_id": 2})
    assert response.status_code == 422
    assert db.execute("SELECT count(*) FROM gyms").fetchone()[0] == 2


@pytest.mark.parametrize("change", [
    {"name": "   "},
    {"address": ""},
    {"latitude": 91},
    {"longitude": -180.5},
    {"photo_url": "javascript:alert(1)"},
    {"photo_url": "/relative/photo.jpg"},
    {"photo_url": "http://example.com/photo.jpg"},
    {"photo_url": "https://user:pw@example.com/photo.jpg"},
    {"name": "Gym\x00"},
])
def test_register_rejects_invalid_listing(client, db, change):
    assert client.post(GYMS, json={**NEW_GYM, **change}).status_code == 422
    assert db.execute("SELECT count(*) FROM gyms").fetchone()[0] == 2


def test_blank_photo_and_accessibility_are_optional(client, db):
    body = {k: v for k, v in NEW_GYM.items() if k != "accessibility_info"} | {"photo_url": " "}
    created = client.post(GYMS, json=body).json()
    *_, accessibility, photo = gym_row(db, created["gym_id"])
    assert (accessibility, photo) == ("", None)


def test_edit_own_listing_changes_only_fields_sent(client, db):
    before = gym_row(db, 1)
    response = client.patch(f"{GYMS}/1", json={
        "name": "Hunter's Point South Fitness",
        "latitude": 40.7431,
        "photo_url": "https://example.com/hps.jpg",
    })
    assert response.status_code == 200
    after = gym_row(db, 1)
    assert after[1:4] == ("Hunter's Point South Fitness", before[2], 40.7431)
    assert after[4:6] == before[4:6]
    assert after[6] == "https://example.com/hps.jpg"
    assert response.json()["name"] == "Hunter's Point South Fitness"


def test_null_photo_removes_it(client, db):
    client.patch(f"{GYMS}/1", json={"photo_url": "https://example.com/hps.jpg"})
    assert client.patch(f"{GYMS}/1", json={"photo_url": None}).status_code == 200
    assert gym_row(db, 1)[6] is None


@pytest.mark.parametrize("body", [{}, {"name": None}, {"latitude": None}, {"municipality_id": 2}])
def test_edit_rejects_empty_or_forbidden_changes(client, db, body):
    before = gym_row(db, 1)
    assert client.patch(f"{GYMS}/1", json=body).status_code == 422
    assert gym_row(db, 1) == before


def test_other_municipality_gym_is_404_and_unchanged(client, db):
    before = gym_row(db, 2)
    response = client.patch(f"{GYMS}/2", json={"name": "Taken over"})
    assert response.status_code == 404
    assert gym_row(db, 2) == before


def test_missing_gym_is_404(client):
    assert client.patch(f"{GYMS}/9999", json={"name": "Nowhere"}).status_code == 404


def test_other_city_staff_register_in_their_own_city(client, sign_in_as, db):
    sign_in_as(*TROY)
    created = client.post(GYMS, json=NEW_GYM).json()
    assert gym_row(db, created["gym_id"])[0] == 2
    assert client.patch(f"{GYMS}/1", json={"name": "Taken over"}).status_code == 404


def test_residents_cannot_register_or_edit(client, sign_in_as, db):
    sign_in_as(1, "resident", None)
    assert client.post(GYMS, json=NEW_GYM).status_code == 403
    assert client.patch(f"{GYMS}/1", json={"name": "Taken over"}).status_code == 403
    assert db.execute("SELECT count(*) FROM gyms").fetchone()[0] == 2
