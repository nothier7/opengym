"""Open and resolved counts behind the Queue badge.

Seed: request 1 is open at gym 1 (municipality 1, NYC); request 2 is open at
gym 2 (municipality 2, Troy). User 3 is NYC staff. The seed reload restores
requests 1 and 2 but cannot delete requests these tests add.
"""

import pytest

SUMMARY = "/api/staff/maintenance-requests/summary"
TROY = (99, "staff", 2)


@pytest.fixture(autouse=True)
def remove_added_requests(db):
    def clean():
        db.execute("DELETE FROM maintenance_requests WHERE request_id > 2")
        db.commit()

    clean()
    yield
    clean()


def report(db, gym_id, equipment_type_id, user_id=1):
    db.execute(
        """INSERT INTO maintenance_requests (user_id, gym_id, equipment_type_id, description)
           VALUES (%s, %s, %s, 'Test report')""",
        (user_id, gym_id, equipment_type_id),
    )
    db.commit()


def test_counts_only_own_municipality(client, sign_in_as):
    assert client.get(SUMMARY).json() == {"open": 1, "resolved": 0, "withdrawn": 0}
    sign_in_as(*TROY)
    assert client.get(SUMMARY).json() == {"open": 1, "resolved": 0, "withdrawn": 0}


def test_new_report_raises_open_count_and_other_city_does_not(client, db):
    report(db, 1, 3)
    report(db, 2, 1, user_id=2)
    assert client.get(SUMMARY).json() == {"open": 2, "resolved": 0, "withdrawn": 0}


def test_resolving_moves_a_request_to_resolved(client):
    assert client.post("/api/staff/maintenance-requests/1/resolve").status_code == 200
    assert client.get(SUMMARY).json() == {"open": 0, "resolved": 1, "withdrawn": 0}


def test_matches_the_queue(client, db):
    report(db, 1, 1)
    client.post("/api/staff/maintenance-requests/1/resolve")
    rows = client.get("/api/staff/maintenance-requests").json()
    summary = client.get(SUMMARY).json()
    assert summary == {
        "open": sum(r["status"] == "open" for r in rows),
        "resolved": sum(r["status"] == "resolved" for r in rows),
        "withdrawn": sum(r["status"] == "withdrawn" for r in rows),
    }


def test_residents_cannot_read_counts(client, sign_in_as):
    sign_in_as(1, "resident", None)
    assert client.get(SUMMARY).status_code == 403


def test_municipality_without_requests_counts_zero(client, sign_in_as):
    sign_in_as(98, "staff", 3)
    assert client.get(SUMMARY).json() == {"open": 0, "resolved": 0, "withdrawn": 0}
