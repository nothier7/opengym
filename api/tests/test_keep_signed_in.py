"""'Keep me signed in': remembered sessions last 30 days, others 8 hours."""
import os
import time

import psycopg
import pytest
from fastapi.testclient import TestClient
from itsdangerous.timed import TimestampSigner

from api.auth.router import tokens
from api.main import app

DOMAIN = "@remember.test"
PASSWORD = "first password"
HOUR = 3600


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
    c = TestClient(app)
    c.post("/api/auth/register", json={"first_name": "Rosa", "last_name": "Diaz",
                                       "email": "rosa" + DOMAIN, "password": PASSWORD})
    yield c
    clean()


def login(client, remember=None, password=PASSWORD):
    body = {"email": "rosa" + DOMAIN, "password": password}
    if remember is not None:
        body["remember"] = remember
    return client.post("/api/auth/login", json=body)


def aged(token, seconds, monkeypatch):
    """Re-sign the token's claims as if it had been issued `seconds` ago."""
    claims = tokens.loads(token)
    now = int(time.time())
    with monkeypatch.context() as m:
        m.setattr(TimestampSigner, "get_timestamp", lambda self: now - seconds)
        return tokens.dumps(claims)


def ok(client, token):
    return client.get("/api/me", headers={"Authorization": "Bearer " + token}).status_code == 200


def test_default_sign_in_is_not_remembered(client):
    assert "r" not in tokens.loads(login(client).json()["access_token"])
    assert "r" not in tokens.loads(login(client, remember=False).json()["access_token"])


def test_remembered_sign_in_is_marked(client):
    assert tokens.loads(login(client, remember=True).json()["access_token"])["r"] == 1


def test_normal_session_ends_after_eight_hours(client, monkeypatch):
    token = login(client).json()["access_token"]
    assert ok(client, aged(token, 7 * HOUR, monkeypatch))
    assert not ok(client, aged(token, 9 * HOUR, monkeypatch))


def test_remembered_session_lasts_thirty_days(client, monkeypatch):
    token = login(client, remember=True).json()["access_token"]
    assert ok(client, aged(token, 9 * HOUR, monkeypatch))
    assert ok(client, aged(token, 29 * 24 * HOUR, monkeypatch))
    assert not ok(client, aged(token, 31 * 24 * HOUR, monkeypatch))


def test_a_forged_remember_flag_is_refused(client):
    token = login(client).json()["access_token"]
    # Swapping in a payload with r=1 breaks the signature.
    forged = tokens.dumps({**tokens.loads(token), "r": 1}).split(".")[0] + "." + ".".join(token.split(".")[1:])
    assert not ok(client, forged)


def test_password_change_keeps_the_kind_of_session(client):
    for remember in (True, False):
        password = PASSWORD if remember else "second password"
        token = login(client, remember=remember, password=password).json()["access_token"]
        changed = client.post("/api/me/password", headers={"Authorization": "Bearer " + token},
                              json={"current_password": password,
                                    "new_password": "second password" if remember else PASSWORD})
        assert changed.status_code == 200
        claims = tokens.loads(changed.json()["access_token"])
        assert (claims.get("r") == 1) is remember


def test_remembered_session_still_ends_on_password_change(client):
    remembered = login(client, remember=True).json()["access_token"]
    other = login(client).json()["access_token"]
    client.post("/api/me/password", headers={"Authorization": "Bearer " + other},
                json={"current_password": PASSWORD, "new_password": "second password"})
    assert not ok(client, remembered)
