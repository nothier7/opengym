"""Resident self-registration through the integrated app and real tokens."""
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app

DOMAIN = "@signup.test"
NEW = {"first_name": " Rosa ", "last_name": "Diaz", "email": "Rosa.Diaz" + DOMAIN,
       "password": "correct horse"}


@pytest.fixture
def client(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url.startswith(("postgresql://postgres:@/postgres?host=/tmp/og-",
                           "postgresql://postgres:@/postgres?host=/private/tmp/og-")):
        pytest.skip("Use bash rehearse.sh --test")
    monkeypatch.setenv("DATABASE_URL", url)

    def clean():
        with psycopg.connect(url) as conn:
            conn.execute("DELETE FROM users WHERE email LIKE %s", ("%" + DOMAIN,))

    clean()
    yield TestClient(app)
    clean()


def bearer(response):
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def test_register_creates_signed_in_resident(client):
    response = client.post("/api/auth/register", json=NEW)
    assert response.status_code == 201
    me = client.get("/api/me", headers=bearer(response)).json()
    assert (me["first_name"], me["role"], me["municipality_id"]) == ("Rosa", "resident", None)


def test_new_account_signs_in_and_stays_out_of_staff_routes(client):
    client.post("/api/auth/register", json=NEW)
    login = client.post("/api/auth/login",
                        json={"email": "rosa.diaz" + DOMAIN, "password": NEW["password"]})
    assert login.status_code == 200
    headers = bearer(login)
    assert client.get("/api/me/maintenance-requests", headers=headers).json() == []
    assert client.get("/api/staff/maintenance-requests", headers=headers).status_code == 403
    gym = {"name": "Mine", "address": "1 Main St", "latitude": 40.7, "longitude": -73.9}
    assert client.post("/api/staff/gyms", headers=headers, json=gym).status_code == 403


def test_email_is_unique_ignoring_case(client):
    taken = client.post("/api/auth/register", json={**NEW, "email": "MAYA.BROOKS@example.test"})
    assert taken.status_code == 409
    assert client.post("/api/auth/register", json=NEW).status_code == 201
    again = client.post("/api/auth/register", json={**NEW, "email": NEW["email"].upper()})
    assert again.status_code == 409


@pytest.mark.parametrize("change", [
    {"role": "staff"},
    {"municipality_id": 1},
    {"first_name": "  "},
    {"last_name": "Diaz\x00"},
    {"email": "rosa\x00@signup.test"},
    {"email": "not-an-email"},
    {"password": "short"},
    {"password": "x" * 129},
])
def test_register_rejects_invalid_or_privileged_requests(client, change):
    assert client.post("/api/auth/register", json={**NEW, **change}).status_code == 422
    assert client.post("/api/auth/login", json={"email": NEW["email"],
                                                "password": NEW["password"]}).status_code == 401
