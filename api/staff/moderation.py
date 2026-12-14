"""Staff review moderation for gyms in their own municipality.

GET  /api/staff/reviews                     reviews at your gyms, hidden ones included
POST /api/staff/reviews/{review_id}/hide    hide a review from the public
POST /api/staff/reviews/{review_id}/unhide  show it again

Hiding keeps the row (and its rating) for the record but removes it from the
public review list and from gym ratings. The database trigger from migration
005 also rejects a moderator who is not staff for the gym's municipality.
As elsewhere, a review at another municipality's gym is reported as 404.
"""

from datetime import datetime
from typing import Literal

import psycopg
from fastapi import Depends, HTTPException, Query, status
from pydantic import BaseModel

from .db import get_conn
from .deps import get_current_staff
from .routes import router


class StaffReview(BaseModel):
    review_id: int
    gym_id: int
    gym_name: str
    rating: int
    comment: str
    photo_url: str | None
    created_at: datetime
    updated_at: datetime | None
    reviewer_name: str
    hidden_at: datetime | None
    hidden_by_name: str | None


_SELECT_REVIEWS = """
    SELECT r.review_id, r.gym_id, g.name AS gym_name, r.rating, r.comment,
           r.photo_url, r.created_at, r.updated_at,
           u.first_name || ' ' || left(u.last_name, 1) || '.' AS reviewer_name,
           r.hidden_at,
           m.first_name || ' ' || left(m.last_name, 1) || '.' AS hidden_by_name
      FROM reviews AS r
      JOIN gyms AS g ON g.gym_id = r.gym_id
      JOIN users AS u ON u.user_id = r.user_id
      LEFT JOIN users AS m ON m.user_id = r.hidden_by
     WHERE g.municipality_id = %(municipality_id)s
"""


@router.get("/reviews", response_model=list[StaffReview])
def list_staff_reviews(
    visibility: Literal["visible", "hidden"] | None = Query(None),
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Reviews at the staff member's gyms, newest first."""
    sql = _SELECT_REVIEWS
    if visibility == "visible":
        sql += " AND r.hidden_at IS NULL"
    elif visibility == "hidden":
        sql += " AND r.hidden_at IS NOT NULL"
    sql += " ORDER BY r.created_at DESC, r.review_id DESC"
    return conn.execute(sql, {"municipality_id": staff["municipality_id"]}).fetchall()


def _set_hidden(conn: psycopg.Connection, staff: dict, review_id: int, hide: bool) -> dict:
    params = {
        "municipality_id": staff["municipality_id"],
        "review_id": review_id,
        "user_id": staff["user_id"],
    }
    # Lock the row so two moderators cannot race each other.
    current = conn.execute(
        """
        SELECT r.hidden_at
          FROM reviews AS r
          JOIN gyms AS g ON g.gym_id = r.gym_id
         WHERE r.review_id = %(review_id)s
           AND g.municipality_id = %(municipality_id)s
           FOR UPDATE OF r
        """,
        params,
    ).fetchone()
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found.")
    if (current["hidden_at"] is not None) == hide:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This review is already hidden." if hide else "This review is already visible.",
        )
    try:
        if hide:
            conn.execute(
                """UPDATE reviews SET hidden_at = now(), hidden_by = %(user_id)s
                    WHERE review_id = %(review_id)s""",
                params,
            )
        else:
            conn.execute(
                """UPDATE reviews SET hidden_at = NULL, hidden_by = NULL
                    WHERE review_id = %(review_id)s""",
                params,
            )
    except psycopg.errors.CheckViolation:
        # The moderation trigger's own guard. The municipality filter above
        # should prevent this, but never report a rejected change as success.
        conn.rollback()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can't moderate this review.") from None
    review = conn.execute(_SELECT_REVIEWS + " AND r.review_id = %(review_id)s", params).fetchone()
    # Commit before responding, as the resolve route does.
    conn.commit()
    return review


@router.post(
    "/reviews/{review_id}/hide",
    response_model=StaffReview,
    responses={
        404: {"description": "No such review at your municipality's gyms."},
        409: {"description": "The review is already hidden."},
    },
)
def hide_review(
    review_id: int,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    return _set_hidden(conn, staff, review_id, hide=True)


@router.post(
    "/reviews/{review_id}/unhide",
    response_model=StaffReview,
    responses={
        404: {"description": "No such review at your municipality's gyms."},
        409: {"description": "The review is already visible."},
    },
)
def unhide_review(
    review_id: int,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    return _set_hidden(conn, staff, review_id, hide=False)
