"""Local-only rehearsal. Each launch uses a new, disposable PostgreSQL cluster."""
import os
import secrets
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import pgserver
import psycopg
import uvicorn

from api.auth.router import passwords


def seed(url, password):
    with psycopg.connect(url, autocommit=True) as conn:
        for migration in sorted(Path("db/migrations").glob("*.sql")):
            conn.execute(migration.read_text())
        conn.execute(Path("db/seeds/demo_seed.sql").read_text())
        conn.execute(Path("db/seeds/queens_gyms.sql").read_text())
        conn.execute(Path("db/tests/verify_demo.sql").read_text())
        for user_id in (1, 2, 3):
            conn.execute("UPDATE users SET password_hash = %s WHERE user_id = %s",
                         (passwords.hash(password), user_id))


def main():
    if sys.argv[1:2] == ["--inspect"]:
        subprocess.run([sys.executable, "-m", "api.inspect_demo", sys.argv[2]], check=True)
        return
    # Short socket path on macOS. Never run seeds or tests on a configured DB.
    db = pgserver.get_server(tempfile.mkdtemp(prefix="og-", dir="/tmp"), cleanup_mode="delete")
    try:
        url = db.get_uri()
        os.environ["DATABASE_URL"] = url
        if "--test" in sys.argv:
            os.environ["TEST_DATABASE_URL"] = url
            seed(url, secrets.token_hex())
            # Discovery rebuilds both schemas, so run it last in this disposable cluster.
            for suite in ("api/tests", "api/resident/tests", "api/staff/tests",
                          "api/reporting/tests", "api/discovery/tests"):
                subprocess.run([sys.executable, "-m", "pytest", "-q", suite], check=True)
            return
        password = os.environ.get("OPENGYM_DEMO_PASSWORD") or secrets.token_urlsafe(9)
        seed(url, password)
        with psycopg.connect(url) as conn:
            conn.execute(Path("db/seeds/rehearsal_history.sql").read_text())
        print("Inspect PostgreSQL in a second terminal from the repo root:")
        print(shlex.join(["bash", "rehearse.sh", "--inspect", url]))
        print(f"Temporary password for the three demo accounts: {password}", flush=True)
        uvicorn.run("api.main:app", host="127.0.0.1", port=int(os.getenv("PORT", "8036")),
                    access_log=False)
    finally:
        db.cleanup()


if __name__ == "__main__":
    main()
