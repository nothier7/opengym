"""Fixtures for the staff route tests.

These tests write to the database and reload the demo seed, so they refuse to
run against anything but a local database.
"""

import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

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
            "Staff tests reset demo data; point DATABASE_URL at a local database.",
            returncode=2,
        )
    return url


@pytest.fixture(autouse=True)
def fresh_seed():
    """Reload the demo seed before and after each test."""
    url = _require_local_database()
    with psycopg.connect(url) as conn:
        conn.execute(SEED)
    yield
    with psycopg.connect(url) as conn:
        conn.execute(SEED)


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
def db():
    with psycopg.connect(_require_local_database()) as conn:
        yield conn
