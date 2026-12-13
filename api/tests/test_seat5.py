"""Regression checks for sign-in boundaries and the deployment entry point."""
import os
import sys

import psycopg
import pytest
from fastapi.testclient import TestClient

from api import container
from api.main import app
from api.supabase import check


def test_hosted_container_requires_stable_secret(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["api.container"])
    monkeypatch.delenv("OPENGYM_SECRET", raising=False)
    with pytest.raises(SystemExit, match="OPENGYM_SECRET"):
        container.main()


def test_local_container_refuses_external_database(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["api.container", "--local"])
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.invalid/postgres")
    with pytest.raises(SystemExit, match="Local Compose"):
        container.main()


def test_integrated_auth(monkeypatch):
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url.startswith(("postgresql://postgres:@/postgres?host=/tmp/og-",
                           "postgresql://postgres:@/postgres?host=/private/tmp/og-")):
        pytest.skip("Use bash rehearse.sh --test")
    monkeypatch.setenv("DATABASE_URL", url)
    client = TestClient(app)
    assert client.get("/healthz").json() == {"status": "ok"}
    for path in ("/api/me", "/api/me/maintenance-requests", "/api/staff/maintenance-requests",
                 "/api/staff/maintenance-requests/summary",
                 "/api/staff/reports/maintenance", "/api/staff/advertising"):
        assert client.get(path).status_code == 401
    with psycopg.connect(url) as conn, conn.transaction(force_rollback=True):
        conn.execute("UPDATE users SET role='resident', municipality_id=NULL WHERE user_id=3")
        with pytest.raises(SystemExit, match="staff"):
            check(conn)
