"""These tests reload the demo seed, so they only run against a local database."""

import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

from api.reporting.dev_app import app  # noqa: E402
from api.reporting.deps import get_current_user  # noqa: E402

SEED = "".join((REPO_ROOT / "db" / "seeds" / name).read_text()
               for name in ("demo_seed.sql", "queens_gyms.sql"))


def _local_url() -> str:
    url = os.environ.get("DATABASE_URL", "")
    if not url or urlparse(url).hostname not in (None, "", "localhost", "127.0.0.1"):
        pytest.exit("Point DATABASE_URL at a local database.", returncode=2)
    return url


@pytest.fixture
def db():
    with psycopg.connect(_local_url(), autocommit=True) as conn:
        conn.execute(SEED)
        yield conn
        conn.execute(SEED)


@pytest.fixture
def client(db):
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sign_in_as():
    def _sign_in(user_id: int, role: str, municipality_id: int | None):
        app.dependency_overrides[get_current_user] = lambda: {
            "user_id": user_id,
            "role": role,
            "municipality_id": municipality_id,
        }

    return _sign_in
