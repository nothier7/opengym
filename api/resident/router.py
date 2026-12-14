"""Seat 3: resident reviews and maintenance reports.

Routes (field names follow the README contract; extra display fields are marked):

    GET  /api/gyms/{gym_id}/reviews        public, optional ?limit=1..50
    POST /api/gyms/{gym_id}/reviews        signed-in resident
    PUT  /api/reviews/{review_id}          the resident who wrote it
    DELETE /api/reviews/{review_id}        the resident who wrote it
    POST /api/maintenance-requests         signed-in resident
    GET  /api/me/maintenance-requests      signed-in resident
    POST /api/maintenance-requests/{request_id}/withdraw
                                           the resident who reported it, while open

Reviews hidden by staff moderation (migration 005) are left out of the public list.

The user ID always comes from the signed-in account, never from the request body.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator

from api.photos import PhotoUrl

from .deps import get_conn, require_resident

router = APIRouter(prefix="/api", tags=["resident"])

MAX_TEXT = 1000


def _no_nul(value: str) -> str:
    # PostgreSQL text cannot store NUL: refuse it as bad input, not a server error.
    if "\x00" in value:
        raise ValueError("Remove unsupported characters.")
    return value


# ---------- Schemas ----------


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=MAX_TEXT)
    photo_url: PhotoUrl = None  # optional link to an image hosted elsewhere

    @field_validator("comment")
    @classmethod
    def strip_comment(cls, value: str) -> str:
        return _no_nul(value).strip()


class ReviewOut(BaseModel):
    review_id: int
    user_id: int
    rating: int
    comment: str
    photo_url: str | None
    created_at: datetime
    updated_at: datetime | None  # set by the database when the review is edited
    reviewer_name: str  # extra: "Maya B." for display


class MaintenanceRequestIn(BaseModel):
    gym_id: int
    equipment_type_id: int
    description: str = Field(min_length=1, max_length=MAX_TEXT)
    photo_url: PhotoUrl = None  # optional link to a photo of the problem

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        value = _no_nul(value).strip()
        if not value:
            raise ValueError("Describe the problem.")
        return value


class MaintenanceRequestOut(BaseModel):
    request_id: int
    gym_id: int
    equipment_type_id: int
    description: str
    status: Literal["open", "resolved", "withdrawn"]
    created_at: datetime
    resolved_at: datetime | None
    withdrawn_at: datetime | None
    due_at: datetime | None
    photo_url: str | None
    resolution_note: str | None = None  # staff's note when resolving (Seat 4)
    gym_name: str  # extra
    equipment_name: str  # extra


# ---------- SQL ----------

REVIEW_COLUMNS = """
    r.review_id, r.user_id, r.rating, r.comment, r.photo_url, r.created_at, r.updated_at,
    u.first_name || ' ' || left(u.last_name, 1) || '.' AS reviewer_name
"""

REQUEST_COLUMNS = """
    m.request_id, m.gym_id, m.equipment_type_id, m.description, m.status,
    m.created_at, m.resolved_at, m.withdrawn_at, m.photo_url, m.resolution_note, m.due_at,
    g.name AS gym_name, e.name AS equipment_name
"""


def _ensure_gym_exists(conn: psycopg.Connection, gym_id: int) -> None:
    if conn.execute("SELECT 1 FROM gyms WHERE gym_id = %s", (gym_id,)).fetchone() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Gym {gym_id} was not found.")


# ---------- Reviews ----------


class ResidentReviewOut(ReviewOut):
    hidden: bool


@router.get("/me/gyms/{gym_id}/reviews", response_model=list[ResidentReviewOut])
def resident_reviews(
    gym_id: int,
    response: Response,
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Include the caller's own moderated review so they can still edit it."""
    response.headers["Cache-Control"] = "private, no-store"
    _ensure_gym_exists(conn, gym_id)
    return conn.execute(
        f"""SELECT {REVIEW_COLUMNS}, r.hidden_at IS NOT NULL AS hidden
              FROM reviews r JOIN users u ON u.user_id = r.user_id
             WHERE r.gym_id = %s AND (r.hidden_at IS NULL OR r.user_id = %s)
             ORDER BY r.created_at DESC, r.review_id DESC""",
        (gym_id, user["user_id"]),
    ).fetchall()


@router.get("/gyms/{gym_id}/reviews", response_model=list[ReviewOut])
def list_reviews(
    gym_id: int,
    limit: int | None = Query(default=None, ge=1, le=50, description="Newest reviews only"),
    conn: psycopg.Connection = Depends(get_conn),
):
    _ensure_gym_exists(conn, gym_id)
    # LIMIT NULL returns every row, so one query serves both cases.
    return conn.execute(
        f"""
        SELECT {REVIEW_COLUMNS}
          FROM reviews AS r
          JOIN users AS u ON u.user_id = r.user_id
         WHERE r.gym_id = %s
           AND r.hidden_at IS NULL  -- hidden by staff moderation (Seat 4)
         ORDER BY r.created_at DESC, r.review_id DESC
         LIMIT %s
        """,
        (gym_id, limit),
    ).fetchall()


@router.post(
    "/gyms/{gym_id}/reviews",
    response_model=ReviewOut,
    status_code=status.HTTP_201_CREATED,
)
def create_review(
    gym_id: int,
    body: ReviewIn,
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    _ensure_gym_exists(conn, gym_id)
    try:
        created = conn.execute(
            f"""
            WITH r AS (
                INSERT INTO reviews (user_id, gym_id, rating, comment, photo_url)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
            )
            SELECT {REVIEW_COLUMNS}
              FROM r
              JOIN users AS u ON u.user_id = r.user_id
            """,
            (user["user_id"], gym_id, body.rating, body.comment, body.photo_url),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        conn.rollback()
        raise HTTPException(409, "You already reviewed this gym. Edit your existing review instead.") from None
    # Commit before responding, as the staff routes do: a client that refetches
    # right after the 201 must already see the new review.
    conn.commit()
    return created


# A review that doesn't exist and one written by someone else get the same 404,
# so these routes never confirm who wrote what beyond what the list shows.
REVIEW_NOT_FOUND = "That review was not found among your reviews."


@router.put("/reviews/{review_id}", response_model=ReviewOut)
def update_review(
    review_id: int,
    body: ReviewIn,
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Replace the rating, comment and photo of the signed-in resident's own review."""
    updated = conn.execute(
        f"""
        WITH r AS (
            UPDATE reviews
               SET rating = %s, comment = %s, photo_url = %s
             WHERE review_id = %s AND user_id = %s
            RETURNING *
        )
        SELECT {REVIEW_COLUMNS}
          FROM r
          JOIN users AS u ON u.user_id = r.user_id
        """,
        (body.rating, body.comment, body.photo_url, review_id, user["user_id"]),
    ).fetchone()
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, REVIEW_NOT_FOUND)
    conn.commit()
    return updated


@router.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_review(
    review_id: int,
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Delete the signed-in resident's own review."""
    deleted = conn.execute(
        "DELETE FROM reviews WHERE review_id = %s AND user_id = %s RETURNING review_id",
        (review_id, user["user_id"]),
    ).fetchone()
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, REVIEW_NOT_FOUND)
    conn.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Maintenance requests ----------


@router.post(
    "/maintenance-requests",
    response_model=MaintenanceRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def create_maintenance_request(
    body: MaintenanceRequestIn,
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    _ensure_gym_exists(conn, body.gym_id)
    try:
        result = conn.execute(
            "CALL submit_maintenance_request(%s, %s, %s, %s, NULL)",
            (user["user_id"], body.gym_id, body.equipment_type_id, body.description),
        ).fetchone()
    except psycopg.errors.ForeignKeyViolation:
        # The composite FK to gym_equipment rejects equipment this gym doesn't have.
        raise HTTPException(
            422,
            "That equipment isn't listed at this gym.",
        ) from None
    except psycopg.errors.RaiseException:
        # Migration 004: quantity 0 means the equipment is out of service.
        raise HTTPException(
            422,
            "That equipment is out of service at this gym.",
        ) from None
    if body.photo_url is not None:
        # The submission procedure (Seat 1) takes no photo, so attach it in the
        # same transaction: the report and its photo are saved together or not at all.
        conn.execute(
            "UPDATE maintenance_requests SET photo_url = %s WHERE request_id = %s",
            (body.photo_url, result["new_request_id"]),
        )
    created = conn.execute(
        f"""SELECT {REQUEST_COLUMNS}
              FROM maintenance_requests m
              JOIN gyms g ON g.gym_id = m.gym_id
              JOIN equipment_types e ON e.equipment_type_id = m.equipment_type_id
             WHERE m.request_id = %s""",
        (result["new_request_id"],),
    ).fetchone()
    conn.commit()
    return created


@router.get("/me/maintenance-requests", response_model=list[MaintenanceRequestOut])
def list_my_maintenance_requests(
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    return conn.execute(
        f"""
        SELECT {REQUEST_COLUMNS}
          FROM maintenance_requests AS m
          JOIN gyms AS g ON g.gym_id = m.gym_id
          JOIN equipment_types AS e ON e.equipment_type_id = m.equipment_type_id
         WHERE m.user_id = %s
         ORDER BY m.created_at DESC, m.request_id DESC
        """,
        (user["user_id"],),
    ).fetchall()


REQUEST_NOT_FOUND = "That report was not found among your reports."


@router.post("/maintenance-requests/{request_id}/withdraw", response_model=MaintenanceRequestOut)
def withdraw_maintenance_request(
    request_id: int,
    user: dict = Depends(require_resident),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Take back the signed-in resident's own open report, e.g. one sent by mistake.

    Someone else's report gets the same 404 as a missing one. A report that is
    already resolved or withdrawn gets 409.
    """
    row = conn.execute(
        "SELECT status FROM maintenance_requests WHERE request_id = %s AND user_id = %s FOR UPDATE",
        (request_id, user["user_id"]),
    ).fetchone()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, REQUEST_NOT_FOUND)
    if row["status"] != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, f"This report is already {row['status']}.")
    # The row is locked, so a staff resolve waits for this to finish.
    try:
        conn.execute("CALL withdraw_maintenance_request(%s, %s)", (request_id, user["user_id"]))
    except psycopg.errors.RaiseException:
        # Staff resolved it between the check above and this call.
        conn.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This report is no longer open.") from None
    withdrawn = conn.execute(
        f"""SELECT {REQUEST_COLUMNS}
              FROM maintenance_requests m
              JOIN gyms g ON g.gym_id = m.gym_id
              JOIN equipment_types e ON e.equipment_type_id = m.equipment_type_id
             WHERE m.request_id = %s""",
        (request_id,),
    ).fetchone()
    conn.commit()
    return withdrawn
