"""Database connection for the staff routes.

Seat 5 may replace this with the app's shared connection dependency. Any
replacement must yield a psycopg connection that returns rows as dicts.
"""

import os
from collections.abc import Iterator

import psycopg
from psycopg.rows import dict_row


def get_conn() -> Iterator[psycopg.Connection]:
    """Yield one connection per request, committing only if the route succeeds."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env.")
    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        # The context manager commits on a clean exit and rolls back on error.
        yield conn
