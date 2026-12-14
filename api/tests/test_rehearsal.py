"""Run via bash rehearse.sh --test against its private cluster."""
import csv
import io
import os
import secrets

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.auth.router import passwords


def test_rehearsal(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL")
    sockets = ("postgresql://postgres:@/postgres?host=/private/tmp/og-",
               "postgresql://postgres:@/postgres?host=/tmp/og-")
    if not url or not url.startswith(sockets):
        pytest.skip("Use bash rehearse.sh --test")
    monkeypatch.setenv("DATABASE_URL", url)
    password = secrets.token_urlsafe()
    with psycopg.connect(url) as db:
        db.execute("UPDATE users SET password_hash = %s", (passwords.hash(password),))
    client = TestClient(app)

    def sign_in(name):
        response = client.post("/api/auth/login", json={
            "email": name + "@example.test", "password": password,
        })
        assert response.status_code == 200
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    queue = "/api/staff/maintenance-requests"
    assert client.get(queue, headers={"X-Dev-User-Id": "3"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "sam.patel@example.test",
                                                "password": "wrong"}).status_code == 401
    maya, evan, sam = map(sign_in, ("maya.brooks", "evan.reed", "sam.patel"))
    assert client.get("/api/me", headers=sam).json()["role"] == "staff"
    assert client.get(queue, headers=maya).status_code == 403
    assert client.get("/api/me/maintenance-requests", headers=sam).status_code == 403
    assert client.post("/api/gyms/1/reviews", headers=sam, json={"rating": 4}).status_code == 403
    assert client.post("/api/maintenance-requests", headers=sam, json={
        "gym_id": 1, "equipment_type_id": 1, "description": "Issue"
    }).status_code == 403
    gyms = client.get("/api/gyms").json()
    assert len(gyms) == 5
    by_id = {gym["gym_id"]: gym for gym in gyms}
    assert by_id[1]["average_rating"] == 4.0
    assert by_id[1]["review_count"] == 1
    assert by_id[2]["average_rating"] == 3.0
    assert by_id[2]["review_count"] == 1
    assert len(client.get("/api/gyms/1").json()["equipment"]) == 3
    assert client.get("/api/gyms/999").status_code == 404
    reviews = "/api/gyms/1/reviews"
    review = client.post(reviews, headers=maya, json={"rating": 5, "comment": "Great view!"})
    assert review.status_code == 201
    assert client.get(reviews, headers=evan).json()[0] == review.json()
    gym_after_review = next(g for g in client.get("/api/gyms").json() if g["gym_id"] == 1)
    assert gym_after_review["average_rating"] == 4.5
    assert gym_after_review["review_count"] == 2
    review_id = review.json()["review_id"]
    moderation = f"/api/staff/reviews/{review_id}"
    personal = "/api/me/gyms/1/reviews"
    assert client.post(moderation + "/hide", headers=sam).status_code == 200
    assert client.get(personal).status_code == 401
    assert client.get(personal, headers=sam).status_code == 403
    own = client.get(personal, headers=maya)
    assert "no-store" in own.headers["cache-control"]
    assert any(r["review_id"] == review_id and r["hidden"] for r in own.json())
    assert client.put(f"/api/reviews/{review_id}", headers=maya,
                      json={"rating": 5, "comment": "Edited view"}).status_code == 200
    for response in (client.get(reviews), client.get(personal, headers=evan)):
        assert all(r["review_id"] != review_id for r in response.json())
    assert client.post(moderation + "/unhide", headers=sam).status_code == 200
    assert any(r["comment"] == "Edited view" for r in client.get(reviews).json())

    payload = {"gym_id": 1, "equipment_type_id": 1, "description": "Loose grip",
               "photo_url": "https://example.com/grip.jpg"}
    report = client.post("/api/maintenance-requests", headers=maya, json=payload)
    assert report.status_code == 201
    rid = report.json()["request_id"]
    history = "/api/me/maintenance-requests"
    assert rid not in [r["request_id"] for r in client.get(history, headers=evan).json()]
    queued = client.get(queue, headers=sam).json()[0]
    assert queued["request_id"] == rid and queued["photo_url"] == payload["photo_url"]
    assert client.post(queue + "/2/resolve", headers=sam).status_code == 404
    resolution = {"resolution_note": "Grip replaced", "condition_status": "good"}
    assert client.post(f"{queue}/{rid}/resolve", headers=sam, json=resolution).status_code == 200
    resolved = client.get(history, headers=maya).json()[0]
    assert resolved["status"] == "resolved" and resolved["resolution_note"] == "Grip replaced"
    metrics = "/api/staff/reports/maintenance"
    assert client.get(metrics + ".csv", headers=maya).status_code == 403
    data = client.get(metrics, headers=sam).json()
    rows = list(csv.DictReader(io.StringIO(client.get(metrics + ".csv", headers=sam).content.decode("utf-8-sig"))))
    assert rows == [{k: str(v) for k, v in row.items()} for row in data]
    assert any(row["status"] == "resolved" and row["request_count"] > 0 for row in data)
    assert client.get("/api/staff/revenue", headers=maya).status_code == 403
    revenue = client.get("/api/staff/revenue", headers=sam).json()
    assert revenue["price"] == 900 and revenue["billing_cycle"] == "annual"
    assert client.get("/api/staff/advertising", headers=maya).status_code == 403
    campaigns = client.get("/api/staff/advertising", headers=sam).json()
    assert float(campaigns[0]["monthly_fee"]) == 125
    public_ads = client.get("/api/ads/active").json()
    assert public_ads[0]["partner_name"] == "Hudson Cycle & Repair"
    assert "image_url" in public_ads[0]
    assert "monthly_fee" not in public_ads[0]
    with psycopg.connect(url) as db:
        for sql in ("INSERT INTO reviews (user_id, gym_id, rating) VALUES (3, 1, 4)",
                    "CALL submit_maintenance_request(3, 1, 1, 'test', NULL)"):
            with pytest.raises(psycopg.errors.CheckViolation), db.transaction():
                db.execute(sql)
        with db.transaction(force_rollback=True):
            new_id, = db.execute("CALL submit_maintenance_request(1, 1, 2, 'test', NULL)").fetchone()
            db.execute("CALL resolve_maintenance_request(%s, 1)", (new_id,))
        assert not db.execute("SELECT 1 FROM maintenance_requests WHERE request_id=%s", (new_id,)).fetchone()
