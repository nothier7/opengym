"""Who is signed in, and whether they may use the staff routes."""

import os

import psycopg
from fastapi import Depends, HTTPException, status

from .db import get_conn


def get_current_user(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """TEMPORARY stand-in until Seat 5's auth lands.

    Loads the user named by OPENGYM_DEV_USER_ID (default 3, the seeded staff
    account for municipality 1). Seat 5: replace this with the real bearer-token
    dependency, or register it with
    ``app.dependency_overrides[get_current_user] = <real dependency>``.
    It must return a dict with ``user_id``, ``role`` and ``municipality_id``.
    """
    user_id = int(os.environ.get("OPENGYM_DEV_USER_ID", "3"))
    user = conn.execute(
        "SELECT user_id, role, municipality_id FROM users WHERE user_id = %s",
        (user_id,),
    ).fetchone()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in.")
    return user


def get_current_staff(user: dict = Depends(get_current_user)) -> dict:
    """Allow only staff accounts. The municipality always comes from the account."""
    if user["role"] != "staff" or user["municipality_id"] is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff access only.")
    return user
