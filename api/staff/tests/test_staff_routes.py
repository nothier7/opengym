"""Seat 4 acceptance checks from the README, against the real procedure.

Seed: request 1 is open at gym 1 (municipality 1); request 2 is open at gym 2
(municipality 2); user 3 is staff for municipality 1.
"""

QUEUE = "/api/staff/maintenance-requests"
CONTRACT_FIELDS = {
    "request_id", "gym_id", "equipment_type_id", "description",
    "status", "created_at", "resolved_at",
}


def resolve(client, request_id, condition_status=None):
    if condition_status is None:
        return client.post(f"{QUEUE}/{request_id}/resolve")
    return client.post(
        f"{QUEUE}/{request_id}/resolve",
        json={"condition_status": condition_status},
    )


def request_row(db, request_id):
    return db.execute(
        "SELECT status, resolved_at FROM maintenance_requests WHERE request_id = %s",
        (request_id,),
    ).fetchone()


def test_queue_shows_only_own_municipality(client):
    # Default stand-in user is the seeded staff account (user 3, municipality 1).
    response = client.get(QUEUE)
    assert response.status_code == 200
    rows = response.json()
    assert [row["request_id"] for row in rows] == [1]
    assert CONTRACT_FIELDS <= rows[0].keys()
    assert rows[0]["status"] == "open" and rows[0]["resolved_at"] is None


def test_other_municipality_sees_only_its_own(client, sign_in_as):
    sign_in_as(99, "staff", 2)
    assert [row["request_id"] for row in client.get(QUEUE).json()] == [2]


def test_status_filter(client):
    assert [r["request_id"] for r in client.get(QUEUE, params={"status": "open"}).json()] == [1]
    assert client.get(QUEUE, params={"status": "resolved"}).json() == []
    assert client.get(QUEUE, params={"status": "bogus"}).status_code == 422


def test_resolve_own_request(client, db):
    response = resolve(client, 1)
    assert response.status_code == 200
    body = response.json()
    assert body["request_id"] == 1
    assert body["status"] == "resolved" and body["resolved_at"] is not None
    assert request_row(db, 1)[0] == "resolved"
    # It stays in the queue, now marked resolved.
    queue = client.get(QUEUE).json()
    assert [(r["request_id"], r["status"]) for r in queue] == [(1, "resolved")]


def test_resolve_can_update_equipment_condition(client, db):
    before = db.execute(
        "SELECT updated_at FROM gym_equipment WHERE gym_id = 1 AND equipment_type_id = 2"
    ).fetchone()[0]

    response = resolve(client, 1, "good")

    assert response.status_code == 200
    assert response.json()["condition_status"] == "good"
    inventory = db.execute(
        "SELECT condition_status, updated_at FROM gym_equipment "
        "WHERE gym_id = 1 AND equipment_type_id = 2"
    ).fetchone()
    assert inventory[0] == "good"
    assert inventory[1] > before
    assert request_row(db, 1)[0] == "resolved"


def test_invalid_resolution_condition_does_not_resolve(client, db):
    response = client.post(
        f"{QUEUE}/1/resolve", json={"condition_status": "broken-ish"}
    )
    assert response.status_code == 422
    assert request_row(db, 1) == ("open", None)
    assert db.execute(
        "SELECT condition_status FROM gym_equipment WHERE gym_id = 1 AND equipment_type_id = 2"
    ).fetchone()[0] == "fair"


def test_resolving_twice_conflicts(client):
    assert resolve(client, 1).status_code == 200
    assert resolve(client, 1).status_code == 409


def test_other_municipality_request_is_hidden_and_unchanged(client, db):
    response = resolve(client, 2, "poor")
    assert response.status_code == 404
    assert request_row(db, 2) == ("open", None)
    assert db.execute(
        "SELECT condition_status FROM gym_equipment WHERE gym_id = 2 AND equipment_type_id = 1"
    ).fetchone()[0] == "good"


def test_other_municipality_resolved_request_is_still_404(client, sign_in_as):
    sign_in_as(99, "staff", 2)
    assert resolve(client, 2).status_code == 200
    sign_in_as(3, "staff", 1)
    # Must not become 409, which would reveal that request 2 exists.
    assert resolve(client, 2).status_code == 404


def test_missing_request_is_404(client):
    assert resolve(client, 999999).status_code == 404


def test_residents_are_forbidden(client, sign_in_as, db):
    sign_in_as(1, "resident", None)
    assert client.get(QUEUE).status_code == 403
    assert resolve(client, 1).status_code == 403
    assert request_row(db, 1) == ("open", None)


def test_stand_in_auth_fails_closed_without_dev_user(client, monkeypatch):
    # If the router is mounted without real auth and outside the dev launcher,
    # nobody is treated as staff.
    monkeypatch.delenv("OPENGYM_DEV_USER_ID", raising=False)
    assert client.get(QUEUE).status_code == 401
    assert resolve(client, 1).status_code == 401
