"""Staff equipment inventory, per the schema audit (docs/schema-audit.md).

Seed: gym 1 (municipality 1, NYC) lists types 1-3; gym 2 (municipality 2, Troy)
lists types 1-2. User 3 is NYC staff. The seed reload cannot delete rows these
tests add, so the fixture below removes them.
"""

import pytest

GYMS = "/api/staff/gyms"
TYPES = "/api/staff/equipment-types"
NYC, TROY = (3, "staff", 1), (99, "staff", 2)


def equipment(gym_id):
    return f"{GYMS}/{gym_id}/equipment"


def item(gym_id, type_id):
    return f"{equipment(gym_id)}/{type_id}"


def inventory_row(db, gym_id, type_id):
    return db.execute(
        """SELECT quantity, condition_status FROM gym_equipment
            WHERE gym_id = %s AND equipment_type_id = %s""",
        (gym_id, type_id),
    ).fetchone()


@pytest.fixture(autouse=True)
def remove_added_inventory(db):
    def clean():
        db.execute("DELETE FROM gym_equipment WHERE gym_id = 2 AND equipment_type_id = 3")
        db.execute("DELETE FROM gym_equipment WHERE equipment_type_id > 3")
        db.execute("DELETE FROM equipment_types WHERE equipment_type_id > 3")
        db.commit()

    clean()
    yield
    clean()


@pytest.fixture
def dip_station(db):
    """An equipment type no seeded gym has yet."""
    db.execute(
        "INSERT INTO equipment_types (equipment_type_id, name, category) "
        "VALUES (4, 'Dip station', 'strength')"
    )
    db.commit()
    return 4


def test_gyms_lists_only_own_municipality_with_inventory(client):
    gyms = client.get(GYMS).json()
    assert {g["gym_id"] for g in gyms} == {1, 3, 4, 5}
    hps = next(g for g in gyms if g["gym_id"] == 1)
    names = sorted(e["name"] for e in hps["equipment"])
    assert names == ["Parallel bars", "Pull-up bars", "Sit-up bench"]
    bars = next(e for e in hps["equipment"] if e["equipment_type_id"] == 1)
    assert bars["quantity"] == 2 and bars["condition_status"] == "good"


def test_equipment_types_lists_all_types(client):
    assert [t["equipment_type_id"] for t in client.get(TYPES).json()] == [2, 1, 3]


def test_add_existing_type_to_own_gym(client, sign_in_as, db):
    sign_in_as(*TROY)
    response = client.post(
        equipment(2), json={"equipment_type_id": 3, "quantity": 2, "condition_status": "good"}
    )
    assert response.status_code == 201
    body = response.json()
    assert (body["equipment_type_id"], body["name"], body["quantity"]) == (3, "Sit-up bench", 2)
    assert inventory_row(db, 2, 3) == (2, "good")


def test_duplicate_pair_conflicts(client):
    response = client.post(
        equipment(1), json={"equipment_type_id": 1, "quantity": 1, "condition_status": "good"}
    )
    assert response.status_code == 409


def test_invalid_add_is_rejected(client, db):
    for body in (
        {"equipment_type_id": 4, "quantity": -1, "condition_status": "good"},
        {"equipment_type_id": 4, "quantity": 0, "condition_status": "good"},
        {"equipment_type_id": 4, "quantity": 1, "condition_status": "broken-ish"},
        {"equipment_type_id": 999, "quantity": 1, "condition_status": "good"},
    ):
        assert client.post(equipment(1), json=body).status_code == 422, body
    assert db.execute("SELECT count(*) FROM gym_equipment").fetchone()[0] == 11


def test_nyc_staff_cannot_touch_troy(client, db, dip_station):
    # Troy's gym looks the same as a missing gym: 404 for both add and edit.
    add = client.post(
        equipment(2), json={"equipment_type_id": dip_station, "quantity": 1, "condition_status": "good"}
    )
    assert add.status_code == 404
    edit = client.patch(item(2, 1), json={"quantity": 0})
    assert edit.status_code == 404
    assert client.patch(item(999, 1), json={"quantity": 0}).status_code == 404
    assert inventory_row(db, 2, 1) == (2, "good")
    assert inventory_row(db, 2, dip_station) is None


def test_update_quantity_and_condition_stamps_time(client, db):
    before = db.execute(
        "SELECT updated_at FROM gym_equipment WHERE gym_id = 1 AND equipment_type_id = 2"
    ).fetchone()[0]
    response = client.patch(item(1, 2), json={"quantity": 3, "condition_status": "poor"})
    assert response.status_code == 200
    body = response.json()
    assert (body["quantity"], body["condition_status"]) == (3, "poor")
    assert inventory_row(db, 1, 2) == (3, "poor")
    db.rollback()
    after = db.execute(
        "SELECT updated_at FROM gym_equipment WHERE gym_id = 1 AND equipment_type_id = 2"
    ).fetchone()[0]
    assert after > before


def test_partial_update_keeps_other_field(client, db):
    assert client.patch(item(1, 1), json={"condition_status": "fair"}).status_code == 200
    assert inventory_row(db, 1, 1) == (2, "fair")


def test_out_of_service_keeps_row_and_history(client, db):
    # Request 1 is about gym 1's parallel bars; taking them out of service keeps it.
    assert client.patch(item(1, 2), json={"quantity": 0}).status_code == 200
    assert inventory_row(db, 1, 2) == (0, "fair")
    assert db.execute("SELECT count(*) FROM maintenance_requests WHERE request_id = 1").fetchone()[0] == 1


def test_invalid_update_is_rejected(client, db):
    assert client.patch(item(1, 1), json={}).status_code == 422
    assert client.patch(item(1, 1), json={"quantity": -1}).status_code == 422
    assert client.patch(item(1, 1), json={"condition_status": ""}).status_code == 422
    assert inventory_row(db, 1, 1) == (2, "good")


def test_residents_cannot_view_or_edit_inventory(client, sign_in_as, db):
    sign_in_as(1, "resident", None)
    assert client.get(GYMS).status_code == 403
    assert client.get(TYPES).status_code == 403
    assert client.post(
        equipment(1), json={"equipment_type_id": 1, "quantity": 1, "condition_status": "good"}
    ).status_code == 403
    assert client.patch(item(1, 1), json={"quantity": 0}).status_code == 403
    assert inventory_row(db, 1, 1) == (2, "good")
