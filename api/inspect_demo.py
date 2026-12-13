"""Read the live rehearsal tables without displaying password hashes."""
import sys

import psycopg

QUERIES = {
    "Tables": "SELECT tablename FROM pg_tables WHERE schemaname = current_schema() ORDER BY 1",
    "Accounts": "SELECT user_id, first_name, role, municipality_id FROM users ORDER BY 1",
    "Inventory": "SELECT * FROM gym_equipment ORDER BY gym_id, equipment_type_id",
    "Reviews": "SELECT review_id, user_id, gym_id, rating, comment FROM reviews ORDER BY 1 DESC LIMIT 5",
    "Reports": "SELECT * FROM maintenance_requests ORDER BY request_id DESC LIMIT 5",
    "Procedures": "SELECT routine_name FROM information_schema.routines WHERE routine_schema=current_schema() AND routine_type='PROCEDURE'",
    "Triggers": "SELECT DISTINCT trigger_name, event_object_table FROM information_schema.triggers WHERE trigger_schema=current_schema()",
    "Contracts": "SELECT * FROM municipal_subscriptions JOIN subscription_plans USING (plan_id)",
    "Sponsors": "SELECT name, monthly_fee, start_date, end_date, status FROM partners JOIN ads USING (partner_id)",
}


def inspect_database(conn):
    for title, sql in QUERIES.items():
        result = conn.execute(sql)
        print(f"\n{title}\n" + " | ".join(column.name for column in result.description))
        for row in result:
            print(" | ".join(map(str, row)))


if __name__ == "__main__":
    with psycopg.connect(sys.argv[1]) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        inspect_database(conn)
