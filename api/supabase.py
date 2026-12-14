"""Run the integrated OpenGym demo against persistent Supabase Postgres."""
import argparse
import os
from pathlib import Path

import psycopg
import uvicorn
from dotenv import load_dotenv
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from api.auth.router import passwords

ROOT = Path(__file__).resolve().parents[1]
TABLES = {"municipalities", "users", "gyms", "gym_equipment", "equipment_types",
          "maintenance_requests", "reviews", "partners", "ads", "subscription_plans",
          "municipal_subscriptions"}
PROCEDURES = {
    "submit_maintenance_request",
    "resolve_maintenance_request",
    "withdraw_maintenance_request",
}
TRIGGERS = {
    "reviews_resident_only",
    "requests_resident_only",
    "reviews_stamp_edit_time",
    "reviews_local_staff_moderation",
    "maintenance_requests_local_staff_assignee",
}
REQUIRED_COLUMNS = {
    "reviews": {"updated_at", "hidden_at", "hidden_by"},
    "maintenance_requests": {
        "resolution_note", "photo_url", "withdrawn_at", "assigned_to_user_id", "due_at",
    },
}
REQUIRED_CONSTRAINTS = {
    "reviews_user_gym_unique",
    "reviews_hidden_actor_pair_check",
    "maintenance_requests_resolution_note_status_check",
}
REQUIRED_PRIVILEGES = {
    "reviews": {"UPDATE", "DELETE"},
    "users": {"UPDATE"},
    "equipment_types": {"INSERT"},
    "gym_equipment": {"DELETE"},
    "maintenance_requests": {"UPDATE"},
}
# Migration 004 replaces the submission procedure from 003 under the same name,
# so check its body for the out-of-service rule, not only that it exists.
OUT_OF_SERVICE_RULE = """
    SELECT bool_or(p.prosrc LIKE '%quantity = 0%' AND p.prosrc LIKE '%out of service%')
      FROM pg_proc AS p JOIN pg_namespace AS n ON n.oid = p.pronamespace
     WHERE n.nspname = current_schema() AND p.proname = 'submit_maintenance_request'
"""


def database_url():
    value = os.getenv("DATABASE_URL", "")
    try:
        config = conninfo_to_dict(value)
    except psycopg.Error:
        raise SystemExit("Invalid DATABASE_URL. Use the PostgreSQL URI from Connect.") from None
    host = config.get("host", "")
    if (not host.endswith((".supabase.co", ".pooler.supabase.com"))
            or not config.get("password") or "[" in value
            or "," in host or "hostaddr" in config):
        raise SystemExit("Set DATABASE_URL in opengym/.env to the Supabase Postgres URI.")
    if config.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        raise SystemExit("Add ?sslmode=require to the database URI.")
    return value


def select_schema(conn, schema):
    if schema not in {"opengym", "public"}:
        raise SystemExit("OPENGYM_SCHEMA must be opengym or public.")
    conn.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(schema)))


def initialize(conn, password):
    """Install once in a new schema. CREATE SCHEMA prevents any repeat seed."""
    if not password or len(password) < 12:
        raise SystemExit("Set OPENGYM_DEMO_PASSWORD to at least 12 characters for setup.")
    conn.execute("CREATE SCHEMA opengym")
    conn.execute("REVOKE ALL ON SCHEMA opengym FROM PUBLIC")
    select_schema(conn, "opengym")
    for migration in sorted((ROOT / "db/migrations").glob("*.sql")):
        conn.execute(migration.read_text())
    conn.execute("REVOKE EXECUTE ON ALL ROUTINES IN SCHEMA opengym FROM PUBLIC")
    conn.execute((ROOT / "db/seeds/demo_seed.sql").read_text())
    conn.execute((ROOT / "db/seeds/queens_gyms.sql").read_text())
    for user_id in (1, 2, 3):
        conn.execute("UPDATE users SET password_hash = %s WHERE user_id = %s",
                     (passwords.hash(password), user_id))


def check(conn, *, preview=False):
    from api.inspect_demo import QUERIES

    missing_items = []
    for title, required in (("Tables", TABLES), ("Procedures", PROCEDURES), ("Triggers", TRIGGERS)):
        present = {row[0] for row in conn.execute(QUERIES[title])}
        if missing := required - present:
            if title == "Tables":
                raise SystemExit("Missing tables: " + ", ".join(sorted(missing)))
            missing_items.extend(sorted(missing))
    if "submit_maintenance_request" not in missing_items and not conn.execute(OUT_OF_SERVICE_RULE).fetchone()[0]:
        missing_items.append("out-of-service rule (migration 004)")

    columns = {
        (row[0], row[1]) for row in conn.execute(
            """SELECT table_name, column_name FROM information_schema.columns
                 WHERE table_schema = current_schema()"""
        )
    }
    for table, required in REQUIRED_COLUMNS.items():
        for column in sorted(required - {name for name_table, name in columns if name_table == table}):
            missing_items.append(f"{table}.{column} (migration 005)")

    constraints = {
        row[0] for row in conn.execute(
            """SELECT constraint_name FROM information_schema.table_constraints
                 WHERE table_schema = current_schema()"""
        )
    }
    missing_items.extend(sorted(REQUIRED_CONSTRAINTS - constraints))

    for table, privileges in REQUIRED_PRIVILEGES.items():
        for privilege in sorted(privileges):
            allowed = conn.execute(
                "SELECT has_table_privilege(current_user, %s, %s)",
                (table, privilege),
            ).fetchone()[0]
            if not allowed:
                missing_items.append(f"{privilege} on {table} (migration 006)")
    demo_users = conn.execute("""
        SELECT lower(email), role, municipality_id, password_hash LIKE '$argon2%'
        FROM users
        WHERE lower(email) IN ('maya.brooks@example.test', 'evan.reed@example.test',
                               'sam.patel@example.test')
    """).fetchall()
    ready = {email: (role, city, hashed) for email, role, city, hashed in demo_users}
    for email in ("maya.brooks@example.test", "evan.reed@example.test"):
        if ready.get(email, (None,))[0] != "resident":
            missing_items.append(f"resident {email}")
    staff = ready.get("sam.patel@example.test")
    if not staff or staff[0] != "staff" or staff[1] is None:
        missing_items.append("municipal staff account")
    if any(not hashed for _, _, _, hashed in demo_users):
        missing_items.append("demo account passwords")
    if missing_items:
        message = "Missing " + ", ".join(missing_items)
        if not preview:
            raise SystemExit(message)
        print(message, flush=True)
        return
    print("OpenGym verified 11 tables, 3 procedures (including the out-of-service rule), "
          "5 triggers, the follow-up schema and backend write privileges.")


def provider(url, schema, *, preview=False):
    def get_connection():
        with psycopg.connect(url, connect_timeout=10, prepare_threshold=None,
                             row_factory=dict_row) as conn:
            if preview:
                conn.execute("SET TRANSACTION READ ONLY")
            select_schema(conn, schema)
            yield conn
    return get_connection


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--init", action="store_true", help="Install a fresh private opengym schema once")
    mode.add_argument("--check", action="store_true", help="Check the hosted schema without changes")
    mode.add_argument("--preview", action="store_true", help="Run read-only gym search and reviews")
    mode.add_argument("--inspect", action="store_true", help="Print the live demo tables without hashes")
    args = parser.parse_args()
    load_dotenv(ROOT / ".env", interpolate=False)
    url = database_url()
    schema = os.getenv("OPENGYM_SCHEMA", "opengym")
    with psycopg.connect(url, connect_timeout=10, prepare_threshold=None) as conn:
        if args.init:
            if schema != "opengym":
                raise SystemExit("Setup only creates the private opengym schema.")
            initialize(conn, os.getenv("OPENGYM_DEMO_PASSWORD"))
        else:
            conn.execute("SET TRANSACTION READ ONLY")
            select_schema(conn, schema)
        check(conn, preview=args.preview or args.inspect)
        if args.inspect:
            from api.inspect_demo import inspect_database
            inspect_database(conn)
    if args.init or args.check or args.inspect:
        return
    from api.main import app, use_database
    use_database(provider(url, schema, preview=args.preview))
    if args.preview:
        print("Read-only Supabase preview. Writes are disabled.", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "8037")), access_log=False)


if __name__ == "__main__":
    try:
        main()
    except psycopg.errors.DuplicateSchema:
        raise SystemExit("The opengym schema already exists. Run bash supabase.sh --check.") from None
    except psycopg.Error as exc:
        raise SystemExit(f"Supabase failed ({type(exc).__name__}). Check the database URI, "
                         "project status and database permissions.") from None
