"""Test setup: every test gets a fresh copy of the schema, procedure and demo seed.

Set TEST_DATABASE_URL to a throwaway local database. The tests DROP its public
schema, so never point it at Supabase or the shared demo database.
"""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[3]
SQL_FILES = [
    REPO / "db/migrations/001_schema.sql",
    REPO / "db/migrations/002_resolve_maintenance_request.sql",
    REPO / "db/migrations/003_resident_submissions.sql",
    REPO / "db/seeds/demo_seed.sql",
]

MAYA, EVAN, SAM_STAFF = 1, 2, 3


@pytest.fixture
def db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a throwaway local database to run these tests.")
    if urlparse(url).hostname not in (None, "", "localhost", "127.0.0.1"):
        pytest.exit(
            "These tests wipe their database; TEST_DATABASE_URL must be a local database.",
            returncode=2,
        )
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        for path in SQL_FILES:
            conn.execute(path.read_text())
    return url


@pytest.fixture
def client(db_url, monkeypatch) -> TestClient:
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("OPENGYM_DEV_AUTH", "1")
    from api.resident.dev_app import app

    return TestClient(app)


def as_user(user_id: int) -> dict[str, str]:
    return {"X-Dev-User-Id": str(user_id)}


@pytest.fixture
def sql(db_url):
    """Run SQL directly, e.g. to call Seat 1's procedure as staff would."""

    def run(query: str, params=()):
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute(query, params)

    return run
