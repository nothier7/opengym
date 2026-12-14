"""Fixtures for the staff route tests.

Each test uses a private schema on local PostgreSQL, including API requests
that commit on their own connections. The test role needs CREATE on the database.
"""

import os
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

from api.staff.deps import get_current_user  # noqa: E402
from api.staff.dev_app import app  # noqa: E402

SEED = "".join((REPO_ROOT / "db" / "seeds" / name).read_text()
               for name in ("demo_seed.sql", "queens_gyms.sql"))


def _require_local_database() -> str:
    url = os.environ.get("DATABASE_URL", "")
    host = urlparse(url).hostname
    if not url or host not in (None, "", "localhost", "127.0.0.1"):
        pytest.exit(
            "Staff tests require a local DATABASE_URL.",
            returncode=2,
        )
    return url


@pytest.fixture(autouse=True)
def isolated_schema(monkeypatch):
    """Never seed or clean up tables in the developer's own schema."""
    url = _require_local_database()
    name = f"staff_test_{uuid4().hex}"
    schema = sql.Identifier(name)
    scoped_url = make_conninfo(url, options=f"-csearch_path={name}")
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            monkeypatch.setenv("DATABASE_URL", scoped_url)
            with psycopg.connect(scoped_url) as conn:
                if conn.execute("SELECT current_schema()").fetchone() != (name,):
                    pytest.fail("Refusing to seed outside the private staff test schema")
                for migration in sorted((REPO_ROOT / "db/migrations").glob("*.sql")):
                    conn.execute(migration.read_text())
                conn.execute(SEED)
            yield scoped_url
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sign_in_as():
    """Stand in for Seat 5's auth: sign in as an arbitrary identity."""

    def _sign_in(user_id: int, role: str, municipality_id: int | None):
        app.dependency_overrides[get_current_user] = lambda: {
            "user_id": user_id,
            "role": role,
            "municipality_id": municipality_id,
        }

    return _sign_in


@pytest.fixture
def db(isolated_schema):
    with psycopg.connect(isolated_schema) as conn:
        yield conn
