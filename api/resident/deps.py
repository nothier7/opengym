"""Temporary shared dependencies for the resident routes (Seat 3).

Seat 5 owns real sign-in and the shared database setup. Until that lands:

* ``get_conn`` opens a psycopg connection from ``DATABASE_URL`` with dict rows.
* ``get_current_user`` reads a test user from the ``X-Dev-User-Id`` header, but
  only when ``OPENGYM_DEV_AUTH=1`` is set. Without it every protected route
  returns 401, so mounting this router in a real app fails closed. A header is
  used (rather than one fixed user) because the demo switches between two
  residents.

Seat 5: register the real dependencies in the shared app, the same way as for
the staff routes:

    app.dependency_overrides[resident_deps.get_current_user] = auth.get_current_user
    app.dependency_overrides[resident_deps.get_conn] = db.get_conn

``get_current_user`` must return a dict with ``user_id``, ``role`` and
``municipality_id`` (the same shape ``api/staff`` expects).
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import psycopg
from fastapi import Depends, Header, HTTPException, status
from psycopg.rows import dict_row


def get_conn() -> Iterator[psycopg.Connection]:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env.")
    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        # Commits on a clean exit, rolls back on an exception.
        yield conn


def get_current_user(
    x_dev_user_id: int | None = Header(default=None),
    conn: psycopg.Connection = Depends(get_conn),
) -> dict:
    """TEMPORARY stand-in until Seat 5's auth lands."""
    if os.environ.get("OPENGYM_DEV_AUTH") != "1" or x_dev_user_id is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Sign in required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = conn.execute(
        "SELECT user_id, role, municipality_id FROM users WHERE user_id = %s",
        (x_dev_user_id,),
    ).fetchone()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown user.")
    return user


def require_resident(user: dict = Depends(get_current_user)) -> dict:
    """Allow only resident accounts. The user always comes from the sign-in."""
    if user["role"] != "resident":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only residents can do this.")
    return user
