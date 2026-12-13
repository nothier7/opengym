"""Staff maintenance queue and resolution.

GET  /api/staff/maintenance-requests
GET  /api/staff/maintenance-requests/summary
POST /api/staff/maintenance-requests/{request_id}/resolve

Every query filters by the signed-in staff member's municipality in SQL. A
request from another municipality is reported as 404, the same as a missing
request, so staff cannot learn that it exists.
"""

from datetime import datetime
from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from .db import get_conn
from .deps import get_current_staff

router = APIRouter(prefix="/api/staff", tags=["staff"])


class StaffMaintenanceRequest(BaseModel):
    # Seat 3's request fields, which the README contract requires.
    request_id: int
    gym_id: int
    equipment_type_id: int
    description: str
    status: Literal["open", "resolved"]
    created_at: datetime
    resolved_at: datetime | None
    # Extra display fields so the queue is readable without more lookups.
    gym_name: str
    equipment_name: str
    condition_status: str


class ResolveMaintenanceRequestIn(BaseModel):
    condition_status: Literal["good", "fair", "poor"] | None = None


_SELECT_REQUESTS = """
    SELECT r.request_id, r.gym_id, r.equipment_type_id, r.description,
           r.status, r.created_at, r.resolved_at,
           g.name AS gym_name, e.name AS equipment_name,
           ge.condition_status
      FROM maintenance_requests AS r
      JOIN gyms AS g ON g.gym_id = r.gym_id
      JOIN equipment_types AS e ON e.equipment_type_id = r.equipment_type_id
      JOIN gym_equipment AS ge
        ON ge.gym_id = r.gym_id AND ge.equipment_type_id = r.equipment_type_id
     WHERE g.municipality_id = %(municipality_id)s
"""


@router.get("/maintenance-requests", response_model=list[StaffMaintenanceRequest])
def list_maintenance_requests(
    status_filter: Literal["open", "resolved"] | None = Query(None, alias="status"),
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Requests at gyms in the staff member's municipality, open first, newest first."""
    sql = _SELECT_REQUESTS
    params = {"municipality_id": staff["municipality_id"], "status": status_filter}
    if status_filter is not None:
        sql += " AND r.status = %(status)s"
    sql += " ORDER BY (r.status = 'open') DESC, r.created_at DESC, r.request_id DESC"
    return conn.execute(sql, params).fetchall()


class QueueSummary(BaseModel):
    open: int
    resolved: int


@router.get("/maintenance-requests/summary", response_model=QueueSummary)
def summarize_maintenance_requests(
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """How many requests in the staff member's municipality are open and resolved.

    Cheap enough to poll: the app header shows the open count on Queue.
    """
    return conn.execute(
        """
        SELECT count(*) FILTER (WHERE r.status = 'open') AS open,
               count(*) FILTER (WHERE r.status = 'resolved') AS resolved
          FROM maintenance_requests AS r
          JOIN gyms AS g ON g.gym_id = r.gym_id
         WHERE g.municipality_id = %(municipality_id)s
        """,
        {"municipality_id": staff["municipality_id"]},
    ).fetchone()


@router.post(
    "/maintenance-requests/{request_id}/resolve",
    response_model=StaffMaintenanceRequest,
    responses={
        403: {"description": "The signed-in user is not staff."},
        404: {"description": "No such request in your municipality."},
        409: {"description": "The request is already resolved."},
    },
)
def resolve_maintenance_request(
    request_id: int,
    body: ResolveMaintenanceRequestIn | None = None,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Resolve an open request through Seat 1's stored procedure."""
    params = {"municipality_id": staff["municipality_id"], "request_id": request_id}

    # Lock the row so a concurrent resolve waits instead of racing this one.
    current = conn.execute(
        """
        SELECT r.status, r.gym_id, r.equipment_type_id
          FROM maintenance_requests AS r
          JOIN gyms AS g ON g.gym_id = r.gym_id
         WHERE r.request_id = %(request_id)s
           AND g.municipality_id = %(municipality_id)s
           FOR UPDATE OF r
        """,
        params,
    ).fetchone()
    if current is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Maintenance request not found.")
    if current["status"] != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "Request is already resolved.")

    try:
        conn.execute(
            "CALL resolve_maintenance_request(%(request_id)s, %(municipality_id)s)",
            params,
        )
    except psycopg.errors.RaiseException:
        # The procedure's own guard (SQLSTATE P0001). With the row locked this
        # should not happen, but never report a rejected resolution as success.
        conn.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Request could not be resolved.")

    if body is not None and body.condition_status is not None:
        conn.execute(
            """
            UPDATE gym_equipment
               SET condition_status = %(condition_status)s,
                   updated_at = now()
             WHERE gym_id = %(gym_id)s
               AND equipment_type_id = %(equipment_type_id)s
            """,
            {
                **params,
                "gym_id": current["gym_id"],
                "equipment_type_id": current["equipment_type_id"],
                "condition_status": body.condition_status,
            },
        )

    updated = conn.execute(
        _SELECT_REQUESTS + " AND r.request_id = %(request_id)s", params
    ).fetchone()
    # Commit before responding: FastAPI may close the dependency only after the
    # response is sent, and the client must never see "resolved" before it is saved.
    conn.commit()
    return updated
