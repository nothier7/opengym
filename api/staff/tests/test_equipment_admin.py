"""Creating equipment types and removing equipment listed by mistake.

Seed: gym 1 (NYC) lists types 1-3, and request 1 refers to its parallel bars
(type 2). The cleanup fixture in test_equipment_routes isn't shared, so this
file has its own.
"""

import pytest

GYMS = "/api/staff/gyms"
TYPES = "/api/staff/equipment-types"
TROY = (99, "staff", 2)


def item(gym_id, type_id):
    return f"{GYMS}/{gym_id}/equipment/{type_id}"


@pytest.fixture(autouse=True)
def clean(db):
    def run():
        db.execute("DELETE FROM gym_equipment WHERE equipment_type_id > 3")
        db.execute("DELETE FROM equipment_types WHERE equipment_type_id > 3")
        db.commit()

    run()
    yield
    run()


def create(client, name="Dip station", category="strength"):
    return client.post(TYPES, json={"name": name, "category": category})


def test_create_type_and_add_it_to_a_gym(client):
    created = create(client, "  Dip   station ", " Strength ")
    assert created.status_code == 201
    body = created.json()
    assert (body["name"], body["category"]) == ("Dip station", "strength")
    assert body in client.get(TYPES).json()
    added = client.post(f"{GYMS}/1/equipment",
                        json={"equipment_type_id": body["equipment_type_id"], "quantity": 2, "condition_status": "good"})
    assert added.status_code == 201
    assert added.json()["report_count"] == 0


@pytest.mark.parametrize("name", ["Dip station", "DIP STATION", " dip  station "])
def test_duplicate_names_conflict_ignoring_case_and_category(client, name):
    assert create(client).status_code == 201
    again = create(client, name, "cardio")
    assert again.status_code == 409
    assert "Dip station" in again.json()["detail"]


def test_seeded_names_conflict_too(client):
    assert create(client, "pull-up BARS").status_code == 409


@pytest.mark.parametrize("body", [
    {"name": "", "category": "strength"},
    {"name": "   ", "category": "strength"},
    {"name": "Dip station", "category": ""},
    {"name": "x" * 61, "category": "strength"},
    {"name": "Dip station", "category": "y" * 41},
    {"name": "Dip\x00station", "category": "strength"},
    {"name": "Dip station"},
])
def test_invalid_types_are_refused(client, body):
    assert client.post(TYPES, json=body).status_code == 422


def test_residents_cannot_create_types(client, sign_in_as):
    sign_in_as(1, "resident", None)
    assert create(client).status_code == 403


def test_inventory_shows_report_counts(client, db):
    gym = next(g for g in client.get(GYMS).json() if g["gym_id"] == 1)
    equipment = {e["equipment_type_id"]: e for e in gym["equipment"]}
    for type_id, item in equipment.items():
        expected = db.execute(
            "SELECT count(*) FROM maintenance_requests WHERE gym_id = 1 AND equipment_type_id = %s",
            (type_id,),
        ).fetchone()[0]
        assert item["report_count"] == expected
    assert equipment[3]["report_count"] == 0


def test_remove_equipment_with_no_reports(client, db):
    type_id = create(client).json()["equipment_type_id"]
    client.post(f"{GYMS}/1/equipment", json={"equipment_type_id": type_id, "quantity": 1, "condition_status": "good"})
    assert client.delete(item(1, type_id)).status_code == 204
    assert type_id not in [e["equipment_type_id"] for e in client.get(GYMS).json()[0]["equipment"]]
    # The type itself stays for other gyms.
    assert type_id in [t["equipment_type_id"] for t in client.get(TYPES).json()]
    assert client.delete(item(1, type_id)).status_code == 404


def test_equipment_with_reports_cannot_be_removed(client, db):
    response = client.delete(item(1, 2))
    assert response.status_code == 409
    assert "quantity to 0" in response.json()["detail"]
    assert db.execute("SELECT 1 FROM gym_equipment WHERE gym_id = 1 AND equipment_type_id = 2").fetchone()
    # The failed delete left the connection usable for the next request.
    assert client.get(GYMS).status_code == 200


def test_cannot_remove_another_municipalitys_equipment(client, sign_in_as, db):
    sign_in_as(*TROY)
    assert client.delete(item(1, 3)).status_code == 404
    assert db.execute("SELECT 1 FROM gym_equipment WHERE gym_id = 1 AND equipment_type_id = 3").fetchone()


def test_residents_cannot_remove_equipment(client, sign_in_as):
    sign_in_as(1, "resident", None)
    assert client.delete(item(1, 3)).status_code == 403
