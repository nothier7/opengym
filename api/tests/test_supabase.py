"""Verify hosted mode against the disposable rehearsal server only."""
import os
import secrets

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app, use_database
from api.supabase import check, database_url, initialize, provider, select_schema


def test_hosted_config(monkeypatch):
    url = "postgresql://postgres.demo:example@aws-0-us-east-1.pooler.supabase.com:5432/postgres"
    for unsafe in ("", url, url + "?sslmode=disable", "postgresql://localhost/opengym"):
        monkeypatch.setenv("DATABASE_URL", unsafe)
        with pytest.raises(SystemExit):
            database_url()
    monkeypatch.setenv("DATABASE_URL", url + "?sslmode=require")
    assert database_url() == url + "?sslmode=require"


def test_private_schema(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url.startswith(("postgresql://postgres:@/postgres?host=/tmp/og-",
                           "postgresql://postgres:@/postgres?host=/private/tmp/og-")):
        pytest.skip("Use bash rehearse.sh --test")
    password = secrets.token_urlsafe()
    with psycopg.connect(url) as conn:
        initialize(conn, password)
        check(conn)

    monkeypatch.setattr(app, "dependency_overrides", app.dependency_overrides.copy())
    use_database(provider(url, "opengym"))
    client = TestClient(app)

    def sign_in(name):
        res = client.post("/api/auth/login", json={
            "email": name + "@example.test", "password": password,
        })
        assert res.status_code == 200
        return {"Authorization": "Bearer " + res.json()["access_token"]}

    maya, sam = sign_in("maya.brooks"), sign_in("sam.patel")
    assert len(client.get("/api/gyms").json()) == 5
    report = client.post("/api/maintenance-requests", headers=maya, json={
        "gym_id": 1, "equipment_type_id": 1, "description": "Hosted schema test",
    })
    assert report.status_code == 201
    request_id = report.json()["request_id"]
    path = f"/api/staff/maintenance-requests/{request_id}/resolve"
    assert client.post(path, headers=sam).status_code == 200
    assert client.get("/api/staff/revenue", headers=sam).json()["price"] == 900
    assert client.get("/api/staff/reports/maintenance.csv", headers=sam).status_code == 200

    readonly = provider(url, "opengym", preview=True)()
    try:
        connection = next(readonly)
        assert connection.execute("SHOW transaction_read_only").fetchone()["transaction_read_only"] == "on"
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            connection.execute("UPDATE users SET first_name=first_name WHERE false")
    finally:
        readonly.close()

    with pytest.raises(psycopg.errors.DuplicateSchema), psycopg.connect(url) as conn:
        initialize(conn, secrets.token_urlsafe())
    with psycopg.connect(url) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        select_schema(conn, "opengym")
        check(conn)
        assert conn.execute("SELECT status FROM maintenance_requests WHERE request_id = %s",
                            (request_id,)).fetchone() == ("resolved",)
        assert not conn.execute("SELECT 1 FROM public.maintenance_requests "
                                "WHERE description = 'Hosted schema test'").fetchone()
