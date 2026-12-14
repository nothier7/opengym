"""Account settings through the integrated app: name and password changes, and
password stamps in session tokens."""
import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.auth.router import passwords, tokens
from api.main import app

DOMAIN = "@account.test"
PASSWORD = "first password"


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


def bearer(token):
    return {"Authorization": "Bearer " + token}


def register(client, name="rosa"):
    response = client.post("/api/auth/register", json={
        "first_name": "Rosa", "last_name": "Diaz", "email": name + DOMAIN, "password": PASSWORD})
    assert response.status_code == 201
    return response.json()["access_token"]


def login(client, password, name="rosa"):
    return client.post("/api/auth/login", json={"email": name + DOMAIN, "password": password})


def test_me_includes_name_and_email_but_never_the_hash(client):
    me = client.get("/api/me", headers=bearer(register(client))).json()
    assert (me["first_name"], me["last_name"], me["email"], me["role"]) == ("Rosa", "Diaz", "rosa" + DOMAIN, "resident")
    assert "password_hash" not in me


def test_change_name(client):
    token = register(client)
    response = client.patch("/api/me", json={"first_name": "  Rosalind ", "last_name": "Díaz"}, headers=bearer(token))
    assert response.status_code == 200
    assert (response.json()["first_name"], response.json()["last_name"]) == ("Rosalind", "Díaz")
    me = client.get("/api/me", headers=bearer(token)).json()
    assert (me["first_name"], me["last_name"], me["role"]) == ("Rosalind", "Díaz", "resident")


@pytest.mark.parametrize("body", [
    {"first_name": " ", "last_name": "Diaz"},
    {"first_name": "Rosa"},
    {"first_name": "Rosa", "last_name": "x" * 61},
    {"first_name": "Ro\x00sa", "last_name": "Diaz"},
    {"first_name": "Rosa", "last_name": "Diaz", "role": "staff"},
    {"first_name": "Rosa", "last_name": "Diaz", "email": "else@account.test"},
])
def test_invalid_name_changes_are_refused(client, body):
    token = register(client)
    assert client.patch("/api/me", json=body, headers=bearer(token)).status_code == 422
    me = client.get("/api/me", headers=bearer(token)).json()
    assert (me["first_name"], me["role"], me["email"]) == ("Rosa", "resident", "rosa" + DOMAIN)


def test_signed_out_cannot_change_anything(client):
    assert client.patch("/api/me", json={"first_name": "A", "last_name": "B"}).status_code == 401
    assert client.post("/api/me/password", json={"current_password": "x", "new_password": "y" * 8}).status_code == 401


def test_change_password_ends_other_sessions(client):
    first = register(client)
    other = login(client, PASSWORD).json()["access_token"]
    response = client.post("/api/me/password", headers=bearer(first),
                           json={"current_password": PASSWORD, "new_password": "second password"})
    assert response.status_code == 200
    fresh = response.json()["access_token"]
    assert client.get("/api/me", headers=bearer(fresh)).status_code == 200
    assert client.get("/api/me", headers=bearer(first)).status_code == 401
    assert client.get("/api/me", headers=bearer(other)).status_code == 401
    assert login(client, PASSWORD).status_code == 401
    assert login(client, "second password").status_code == 200


def test_wrong_current_password_is_403_and_keeps_the_session(client):
    token = register(client)
    response = client.post("/api/me/password", headers=bearer(token),
                           json={"current_password": "not it at all", "new_password": "second password"})
    assert response.status_code == 403
    assert client.get("/api/me", headers=bearer(token)).status_code == 200
    assert login(client, PASSWORD).status_code == 200


@pytest.mark.parametrize("new", ["short", "x" * 129])
def test_new_password_length_is_checked(client, new):
    token = register(client)
    response = client.post("/api/me/password", headers=bearer(token),
                           json={"current_password": PASSWORD, "new_password": new})
    assert response.status_code == 422
    assert login(client, PASSWORD).status_code == 200


def test_staff_can_change_their_name_and_keep_their_role(client):
    # A throwaway staff account; sign-up can only create residents.
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("""INSERT INTO users (first_name, last_name, email, password_hash, role, municipality_id)
                        VALUES ('Sid', 'Staff', %s, %s, 'staff', 1)""", ("sid" + DOMAIN, passwords.hash(PASSWORD)))
    sid = login(client, PASSWORD, name="sid").json()["access_token"]
    response = client.patch("/api/me", json={"first_name": "Sidney", "last_name": "Staff"}, headers=bearer(sid))
    assert response.status_code == 200
    me = client.get("/api/me", headers=bearer(sid)).json()
    assert (me["first_name"], me["role"], me["municipality_id"]) == ("Sidney", "staff", 1)
    assert client.get("/api/staff/maintenance-requests", headers=bearer(sid)).status_code == 200


def test_old_style_and_tampered_tokens_are_refused(client):
    token = register(client)
    user_id = client.get("/api/me", headers=bearer(token)).json()["user_id"]
    # Tokens issued before password stamps carried only the user ID.
    assert client.get("/api/me", headers=bearer(tokens.dumps(user_id))).status_code == 401
    assert client.get("/api/me", headers=bearer(tokens.dumps({"u": user_id, "p": "0" * 22}))).status_code == 401
    assert client.get("/api/me", headers=bearer(tokens.dumps({"u": str(user_id), "p": "x"}))).status_code == 401
