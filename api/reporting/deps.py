"""Who is signed in, and whether they may see staff reporting."""

import os

import psycopg
from fastapi import Depends, HTTPException, status

from .db import get_conn


def get_current_user(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """TEMPORARY stand-in until Seat 5's auth lands.

    Loads the user named by OPENGYM_DEV_USER_ID, which only the dev launcher
    sets. Without it every request is refused, so mounting this router in a
    real app before auth is wired fails closed.

    Seat 5: override with the real bearer-token dependency. It must return a
    dict with ``user_id``, ``role`` and ``municipality_id``.
    """
    dev_user_id = os.environ.get("OPENGYM_DEV_USER_ID")
    user = None
    if dev_user_id:
        user = conn.execute(
            "SELECT user_id, role, municipality_id FROM users WHERE user_id = %s",
            (int(dev_user_id),),
        ).fetchone()
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in.")
    return user


def get_current_staff(user: dict = Depends(get_current_user)) -> dict:
    """Allow only staff. The municipality always comes from the account."""
    if user["role"] != "staff" or user["municipality_id"] is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Staff access only.")
    return user
