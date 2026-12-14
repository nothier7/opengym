"""supabase.sh --check must catch a database that has migration 003 but not 004.

Builds a throwaway schema inside a transaction that is always rolled back, so it
leaves the local test database unchanged.
"""
import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
import pytest

from api.auth.router import passwords
from api.supabase import check

ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS = sorted((ROOT / "db/migrations").glob("*.sql"))


@pytest.fixture
def scratch_schema():
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url or urlparse(url).hostname not in (None, "", "localhost", "127.0.0.1"):
        pytest.skip("Set TEST_DATABASE_URL to a local database.")
    with psycopg.connect(url) as conn, conn.transaction(force_rollback=True):
        conn.execute("CREATE SCHEMA og_check_test")
        conn.execute("SET LOCAL search_path TO og_check_test")
        yield conn


def install(conn, migrations):
    for migration in migrations:
        conn.execute(migration.read_text())
    conn.execute((ROOT / "db/seeds/demo_seed.sql").read_text())
    conn.execute((ROOT / "db/seeds/queens_gyms.sql").read_text())
    conn.execute("UPDATE users SET password_hash = %s", (passwords.hash("check-test-pass"),))


def test_check_passes_with_every_migration(scratch_schema, capsys):
    install(scratch_schema, MIGRATIONS)
    check(scratch_schema)
    output = capsys.readouterr().out
    assert "out-of-service rule" in output
    assert "backend write privileges" in output


def test_check_fails_without_migration_004(scratch_schema):
    without_004 = [m for m in MIGRATIONS if not m.name.startswith("004_")]
    assert len(without_004) == len(MIGRATIONS) - 1
    install(scratch_schema, without_004)
    with pytest.raises(SystemExit, match=r"out-of-service rule \(migration 004\)"):
        check(scratch_schema)
