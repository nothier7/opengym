"""Staff maintenance queue and resolution.

GET  /api/staff/maintenance-requests
GET  /api/staff/maintenance-requests/summary
GET  /api/staff/assignees
PATCH /api/staff/maintenance-requests/{request_id}/schedule
POST /api/staff/maintenance-requests/{request_id}/resolve   (optional resolution note)

Every query filters by the signed-in staff member's municipality in SQL. A
request from another municipality is reported as 404, the same as a missing
request, so staff cannot learn that it exists.
"""

from datetime import datetime
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime, BaseModel, Field, FutureDatetime, field_validator

from .db import get_conn
from .deps import get_current_staff

router = APIRouter(prefix="/api/staff", tags=["staff"])

# Residents can withdraw an open request (migration 005), so the queue must
# accept that status too or one withdrawn row would break the whole list.
RequestStatus = Literal["open", "resolved", "withdrawn"]
MAX_NOTE = 1000


class StaffMaintenanceRequest(BaseModel):
    # Seat 3's request fields, which the README contract requires.
    request_id: int
    gym_id: int
    equipment_type_id: int
    description: str
    photo_url: str | None
    assigned_to_user_id: int | None
    assignee_name: str | None
    due_at: datetime | None
    status: RequestStatus
    created_at: datetime
    resolved_at: datetime | None
    withdrawn_at: datetime | None = None
    resolution_note: str | None = None
    # Extra display fields so the queue is readable without more lookups.
    gym_name: str
    equipment_name: str
    condition_status: str


class ResolveMaintenanceRequestIn(BaseModel):
    condition_status: Literal["good", "fair", "poor"] | None = None
    # What the crew did, shown to the resident. Blank means no note.
    resolution_note: str | None = Field(default=None, max_length=MAX_NOTE)

    @field_validator("resolution_note")
    @classmethod
    def clean_note(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if "\x00" in value:
            raise ValueError("The note contains an invalid character.")
        return value.strip() or None


_SELECT_REQUESTS = """
    SELECT r.request_id, r.gym_id, r.equipment_type_id, r.description, r.photo_url,
           r.status, r.created_at, r.resolved_at, r.withdrawn_at, r.resolution_note,
           g.name AS gym_name, e.name AS equipment_name,
           ge.condition_status, r.assigned_to_user_id, r.due_at,
           a.first_name || ' ' || a.last_name AS assignee_name
      FROM maintenance_requests AS r
      LEFT JOIN users a ON a.user_id = r.assigned_to_user_id
      JOIN gyms AS g ON g.gym_id = r.gym_id
      JOIN equipment_types AS e ON e.equipment_type_id = r.equipment_type_id
      JOIN gym_equipment AS ge
        ON ge.gym_id = r.gym_id AND ge.equipment_type_id = r.equipment_type_id
     WHERE g.municipality_id = %(municipality_id)s
"""


@router.get("/maintenance-requests", response_model=list[StaffMaintenanceRequest])
def list_maintenance_requests(
    status_filter: RequestStatus | None = Query(None, alias="status"),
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


class ScheduleChange(BaseModel, extra="forbid"):
    assigned_to_user_id: int | None = Field(None, strict=True, ge=1, le=2147483647)
    due_at: Annotated[AwareDatetime, FutureDatetime] | None = None


@router.get("/assignees")
def assignees(staff: dict = Depends(get_current_staff), conn=Depends(get_conn)):
    return conn.execute(
        """SELECT user_id, first_name || ' ' || last_name AS name
             FROM users WHERE municipality_id = %s AND role = 'staff'
             ORDER BY last_name, first_name, user_id""",
        (staff["municipality_id"],),
    ).fetchall()


@router.patch("/maintenance-requests/{request_id}/schedule", response_model=StaffMaintenanceRequest)
def schedule_repair(request_id: int, body: ScheduleChange,
                    staff: dict = Depends(get_current_staff), conn=Depends(get_conn)):
    """Omitted fields stay unchanged. Explicit null clears the assignment or deadline."""
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "Choose a staff member or a due date to change.")
    params = {"municipality_id": staff["municipality_id"], "request_id": request_id}
    query = _SELECT_REQUESTS + " AND r.request_id = %(request_id)s"
    current = conn.execute(query + " FOR UPDATE OF r", params).fetchone()
    if current is None:
        raise HTTPException(404, "Maintenance request not found.")
    if current["status"] != "open":
        raise HTTPException(409, "Only open requests can be scheduled.")
    try:
        conn.execute(
            """UPDATE maintenance_requests SET assigned_to_user_id = %s, due_at = %s
                WHERE request_id = %s""",
            (changes.get("assigned_to_user_id", current["assigned_to_user_id"]),
             changes.get("due_at", current["due_at"]), request_id),
        )
    except (psycopg.errors.CheckViolation, psycopg.errors.ForeignKeyViolation):
        conn.rollback()
        raise HTTPException(422, "Choose a staff member from this municipality.") from None
    updated = conn.execute(query, params).fetchone()
    conn.commit()
    return updated


class QueueSummary(BaseModel):
    open: int
    resolved: int
    withdrawn: int = 0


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
               count(*) FILTER (WHERE r.status = 'resolved') AS resolved,
               count(*) FILTER (WHERE r.status = 'withdrawn') AS withdrawn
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
        409: {"description": "The request is already resolved or was withdrawn."},
    },
)
def resolve_maintenance_request(
    request_id: int,
    body: ResolveMaintenanceRequestIn | None = None,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Resolve an open request through Seat 1's stored procedure.

    The optional resolution note and equipment condition are saved in the same
    transaction, so the resident never sees a resolved request without its note.
    """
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
    if current["status"] == "withdrawn":
        raise HTTPException(status.HTTP_409_CONFLICT, "The resident withdrew this request.")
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

    if body is not None and body.resolution_note is not None:
        # After the CALL: the schema only allows a note on a resolved request.
        conn.execute(
            """UPDATE maintenance_requests SET resolution_note = %(note)s
                WHERE request_id = %(request_id)s""",
            {**params, "note": body.resolution_note},
        )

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
