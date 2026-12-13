from .conftest import EVAN, MAYA, SAM_STAFF, as_user

# ---------- The demo flow ----------


def test_resident_a_posts_review_and_resident_b_sees_it(client):
    created = client.post(
        "/api/gyms/1/reviews",
        json={"rating": 5, "comment": "  Bars were dry after the rain.  "},
        headers=as_user(MAYA),
    )
    assert created.status_code == 201
    review = created.json()
    assert review["user_id"] == MAYA
    assert review["comment"] == "Bars were dry after the rain."
    assert review["reviewer_name"] == "Maya B."
    assert {"review_id", "user_id", "rating", "comment", "created_at"} <= review.keys()

    # Resident B (and anyone signed out) sees it at the top of the list.
    seen = client.get("/api/gyms/1/reviews", headers=as_user(EVAN)).json()
    assert seen[0]["review_id"] == review["review_id"]
    assert client.get("/api/gyms/1/reviews").json()[0]["review_id"] == review["review_id"]


def test_resident_reports_problem_and_later_sees_it_resolved(client, sql):
    created = client.post(
        "/api/maintenance-requests",
        json={"gym_id": 1, "equipment_type_id": 3, "description": "Bench bolt is loose."},
        headers=as_user(MAYA),
    )
    assert created.status_code == 201
    request = created.json()
    assert request["status"] == "open"
    assert request["resolved_at"] is None
    assert request["equipment_name"] == "Sit-up bench"

    mine = client.get("/api/me/maintenance-requests", headers=as_user(MAYA)).json()
    assert mine[0]["request_id"] == request["request_id"]

    # Staff in municipality 1 resolves it through Seat 1's procedure.
    sql("CALL resolve_maintenance_request(%s, 1)", (request["request_id"],))

    mine = client.get("/api/me/maintenance-requests", headers=as_user(MAYA)).json()
    updated = next(r for r in mine if r["request_id"] == request["request_id"])
    assert updated["status"] == "resolved"
    assert updated["resolved_at"] is not None


def test_my_requests_only_shows_my_own(client):
    maya = client.get("/api/me/maintenance-requests", headers=as_user(MAYA)).json()
    evan = client.get("/api/me/maintenance-requests", headers=as_user(EVAN)).json()
    assert [r["request_id"] for r in maya] == [1]
    assert [r["request_id"] for r in evan] == [2]


# ---------- Rejections ----------


def test_equipment_the_gym_does_not_have_is_rejected(client):
    # Gym 2 has no sit-up bench (equipment type 3).
    response = client.post(
        "/api/maintenance-requests",
        json={"gym_id": 2, "equipment_type_id": 3, "description": "Broken bench"},
        headers=as_user(MAYA),
    )
    assert response.status_code == 422
    assert "isn't listed" in response.json()["detail"]


def test_out_of_service_equipment_is_rejected_but_history_stays(client, sql):
    # Migration 004: quantity 0 keeps the row and its reports but blocks new ones.
    sql("UPDATE gym_equipment SET quantity = 0 WHERE gym_id = 1 AND equipment_type_id = 2")
    response = client.post(
        "/api/maintenance-requests",
        json={"gym_id": 1, "equipment_type_id": 2, "description": "Still wobbly"},
        headers=as_user(MAYA),
    )
    assert response.status_code == 422
    assert "out of service" in response.json()["detail"]
    mine = client.get("/api/me/maintenance-requests", headers=as_user(MAYA)).json()
    # Maya's seeded parallel-bar report (request 1) is still there; nothing new was added.
    assert [r["request_id"] for r in mine] == [1]


def test_unknown_gym_is_404(client):
    assert client.get("/api/gyms/999/reviews").status_code == 404
    assert (
        client.post(
            "/api/gyms/999/reviews", json={"rating": 4}, headers=as_user(MAYA)
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/maintenance-requests",
            json={"gym_id": 999, "equipment_type_id": 1, "description": "x"},
            headers=as_user(MAYA),
        ).status_code
        == 404
    )


def test_bad_input_is_422(client):
    for rating in (0, 6):
        r = client.post("/api/gyms/1/reviews", json={"rating": rating}, headers=as_user(MAYA))
        assert r.status_code == 422
    r = client.post(
        "/api/maintenance-requests",
        json={"gym_id": 1, "equipment_type_id": 1, "description": "   "},
        headers=as_user(MAYA),
    )
    assert r.status_code == 422
    r = client.post(
        "/api/gyms/1/reviews", json={"rating": 4, "comment": "x" * 1001}, headers=as_user(MAYA)
    )
    assert r.status_code == 422


def test_body_cannot_choose_the_user(client):
    r = client.post(
        "/api/gyms/1/reviews",
        json={"rating": 4, "comment": "hi", "user_id": EVAN},
        headers=as_user(MAYA),
    )
    assert r.status_code == 201
    assert r.json()["user_id"] == MAYA


def test_signed_out_is_401(client):
    assert client.post("/api/gyms/1/reviews", json={"rating": 4}).status_code == 401
    assert client.get("/api/me/maintenance-requests").status_code == 401
    assert client.get("/api/me/maintenance-requests", headers=as_user(999)).status_code == 401


def test_staff_cannot_use_resident_routes(client):
    assert (
        client.post("/api/gyms/1/reviews", json={"rating": 4}, headers=as_user(SAM_STAFF)).status_code
        == 403
    )
    assert client.get("/api/me/maintenance-requests", headers=as_user(SAM_STAFF)).status_code == 403


def test_dev_header_is_ignored_without_dev_flag(client, monkeypatch):
    monkeypatch.delenv("OPENGYM_DEV_AUTH")
    assert client.get("/api/me/maintenance-requests", headers=as_user(MAYA)).status_code == 401
