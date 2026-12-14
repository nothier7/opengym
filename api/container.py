"""Render starts against existing tables. Only Compose can seed its local database."""
import argparse
import os
from pathlib import Path

import psycopg
import uvicorn

from api.supabase import check, database_url, initialize, provider, select_schema


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", action="store_true", help="Use only the Compose database")
    args = parser.parse_args()
    if args.local:
        if os.getenv("DATABASE_URL") or os.getenv("RENDER"):
            raise SystemExit("Local Compose mode cannot use a hosted database.")
        url = "postgresql://postgres:local-container-only@db:5432/opengym_local"
        schema = "opengym"
    else:
        if len(os.getenv("OPENGYM_SECRET", "")) < 32:
            raise SystemExit("Configure a private OPENGYM_SECRET of at least 32 characters.")
        url = database_url()
        schema = os.getenv("OPENGYM_SCHEMA", "opengym")

    with psycopg.connect(url, connect_timeout=10, prepare_threshold=None) as conn:
        if args.local and not conn.execute("SELECT to_regnamespace('opengym')").fetchone()[0]:
            initialize(conn, "LocalGymDemoOnly")
            conn.execute(Path("db/seeds/rehearsal_history.sql").read_text())
        else:
            conn.execute("SET TRANSACTION READ ONLY")
            select_schema(conn, schema)
        check(conn)

    from api.main import app, use_database
    use_database(provider(url, schema))
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")), access_log=False)


if __name__ == "__main__":
    main()
