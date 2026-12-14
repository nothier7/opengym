"""Staff equipment inventory for the gyms in their own municipality.

GET    /api/staff/gyms                                         gyms you manage, with inventory
GET    /api/staff/equipment-types                              types you can add to a gym
POST   /api/staff/equipment-types                              create a new type
POST   /api/staff/gyms/{gym_id}/equipment                      add an existing type to a gym
PATCH  /api/staff/gyms/{gym_id}/equipment/{equipment_type_id}  change quantity or condition
DELETE /api/staff/gyms/{gym_id}/equipment/{equipment_type_id}  remove a type no report uses

Inventory lives in the existing gym_equipment junction table. Quantity 0 means
out of service: the row stays so past reports keep their equipment, and
migration 004 stops new reports for it. Removing a row is only for equipment
no report refers to, such as one added by mistake; the database's foreign key
from maintenance_requests enforces that.

Equipment types are shared by every municipality, so staff can create them but
not rename or delete them.

As with the queue, a gym in another municipality is reported as 404, the same
as a missing gym, and the municipality always comes from the signed-in account.
"""

from datetime import datetime
from typing import Literal

import psycopg
from fastapi import Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator

from .db import get_conn
from .deps import get_current_staff
from .routes import router

Condition = Literal["good", "fair", "poor"]
MAX_QUANTITY = 999


class EquipmentType(BaseModel):
    equipment_type_id: int
    name: str
    category: str


class InventoryItem(EquipmentType):
    quantity: int
    condition_status: str
    updated_at: datetime
    report_count: int  # maintenance requests, open or resolved; removal needs 0


def _tidy(value: str) -> str:
    """Trim, collapse inner spaces and refuse blanks or control characters."""
    value = " ".join(value.split())
    if not value:
        raise ValueError("Enter a value.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("Remove unsupported characters.")
    return value


class EquipmentTypeIn(BaseModel):
    name: str = Field(max_length=60)
    category: str = Field(max_length=40)

    @field_validator("name")
    @classmethod
    def tidy_name(cls, value: str) -> str:
        return _tidy(value)

    @field_validator("category")
    @classmethod
    def tidy_category(cls, value: str) -> str:
        # Categories group the discovery filter, so one spelling per category.
        return _tidy(value).lower()


class StaffGym(BaseModel):
    gym_id: int
    name: str
    address: str
    latitude: float
    longitude: float
    accessibility_info: str
    photo_url: str | None
    equipment: list[InventoryItem]


class InventoryIn(BaseModel):
    equipment_type_id: int
    quantity: int = Field(ge=1, le=MAX_QUANTITY)
    condition_status: Condition


class InventoryUpdate(BaseModel):
    quantity: int | None = Field(default=None, ge=0, le=MAX_QUANTITY)
    condition_status: Condition | None = None

    @model_validator(mode="after")
    def something_to_change(self):
        if self.quantity is None and self.condition_status is None:
            raise ValueError("Send quantity, condition_status or both.")
        return self


_SELECT_ITEMS = """
    SELECT ge.gym_id, ge.equipment_type_id, e.name, e.category,
           ge.quantity, ge.condition_status, ge.updated_at,
           (SELECT count(*) FROM maintenance_requests AS m
             WHERE m.gym_id = ge.gym_id
               AND m.equipment_type_id = ge.equipment_type_id)::int AS report_count
      FROM gym_equipment AS ge
      JOIN equipment_types AS e USING (equipment_type_id)
      JOIN gyms AS g ON g.gym_id = ge.gym_id
     WHERE g.municipality_id = %(municipality_id)s
"""


def _lock_own_gym(conn: psycopg.Connection, gym_id: int, municipality_id: int) -> None:
    """404 unless the gym is in this municipality. FOR SHARE keeps it there until commit."""
    gym = conn.execute(
        "SELECT 1 FROM gyms WHERE gym_id = %s AND municipality_id = %s FOR SHARE",
        (gym_id, municipality_id),
    ).fetchone()
    if gym is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gym not found.")


def _item(conn: psycopg.Connection, params: dict) -> dict:
    return conn.execute(
        _SELECT_ITEMS
        + " AND ge.gym_id = %(gym_id)s AND ge.equipment_type_id = %(equipment_type_id)s",
        params,
    ).fetchone()


@router.get("/gyms", response_model=list[StaffGym])
def list_staff_gyms(
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Gyms in the staff member's municipality, each with its inventory."""
    params = {"municipality_id": staff["municipality_id"]}
    gyms = conn.execute(
        """SELECT gym_id, name, address, latitude, longitude, accessibility_info, photo_url
             FROM gyms
            WHERE municipality_id = %(municipality_id)s ORDER BY name, gym_id""",
        params,
    ).fetchall()
    items = conn.execute(_SELECT_ITEMS + " ORDER BY e.name, ge.equipment_type_id", params).fetchall()
    for gym in gyms:
        gym["equipment"] = [item for item in items if item["gym_id"] == gym["gym_id"]]
    return gyms


@router.get("/equipment-types", response_model=list[EquipmentType])
def list_equipment_types(
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    return conn.execute(
        "SELECT equipment_type_id, name, category FROM equipment_types ORDER BY name"
    ).fetchall()


@router.post(
    "/equipment-types",
    response_model=EquipmentType,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "A type with that name already exists, ignoring case."}},
)
def create_equipment_type(
    body: EquipmentTypeIn,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Create an equipment type every municipality can then add to its gyms."""
    # The table's unique key is case-sensitive. Serialize creators of the same
    # name so the case-insensitive check below can't race.
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('equipment_type:' || lower(%s)))", (body.name,))
    existing = conn.execute(
        "SELECT name, category FROM equipment_types WHERE lower(name) = lower(%s)",
        (body.name,),
    ).fetchone()
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"“{existing['name']}” already exists in {existing['category']}. Add it from the list instead.",
        )
    created = conn.execute(
        """INSERT INTO equipment_types (name, category) VALUES (%s, %s)
           RETURNING equipment_type_id, name, category""",
        (body.name, body.category),
    ).fetchone()
    conn.commit()
    return created


@router.post(
    "/gyms/{gym_id}/equipment",
    response_model=InventoryItem,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "No such gym in your municipality."},
        409: {"description": "The gym already lists this equipment type."},
        422: {"description": "Unknown equipment type or invalid quantity or condition."},
    },
)
def add_gym_equipment(
    gym_id: int,
    body: InventoryIn,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Add an existing equipment type to a gym you manage."""
    _lock_own_gym(conn, gym_id, staff["municipality_id"])
    params = {**body.model_dump(), "gym_id": gym_id, "municipality_id": staff["municipality_id"]}
    try:
        conn.execute(
            """INSERT INTO gym_equipment (gym_id, equipment_type_id, quantity, condition_status)
               VALUES (%(gym_id)s, %(equipment_type_id)s, %(quantity)s, %(condition_status)s)""",
            params,
        )
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This gym already lists that equipment. Change its quantity instead.",
        ) from None
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(422, "Unknown equipment type.") from None
    created = _item(conn, params)
    # Commit before responding, as the resolve route does.
    conn.commit()
    return created


@router.patch(
    "/gyms/{gym_id}/equipment/{equipment_type_id}",
    response_model=InventoryItem,
    responses={404: {"description": "No such gym equipment in your municipality."}},
)
def update_gym_equipment(
    gym_id: int,
    equipment_type_id: int,
    body: InventoryUpdate,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Change quantity (0 = out of service) or overall condition. Stamps updated_at."""
    params = {
        "gym_id": gym_id,
        "equipment_type_id": equipment_type_id,
        "municipality_id": staff["municipality_id"],
        "quantity": body.quantity,
        "condition_status": body.condition_status,
    }
    updated = conn.execute(
        """
        UPDATE gym_equipment AS ge
           SET quantity = COALESCE(%(quantity)s, ge.quantity),
               condition_status = COALESCE(%(condition_status)s, ge.condition_status),
               updated_at = now()
          FROM gyms AS g
         WHERE g.gym_id = ge.gym_id
           AND g.municipality_id = %(municipality_id)s
           AND ge.gym_id = %(gym_id)s
           AND ge.equipment_type_id = %(equipment_type_id)s
        RETURNING ge.gym_id
        """,
        params,
    ).fetchone()
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gym equipment not found.")
    item = _item(conn, params)
    conn.commit()
    return item


@router.delete(
    "/gyms/{gym_id}/equipment/{equipment_type_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        404: {"description": "No such gym equipment in your municipality."},
        409: {"description": "Maintenance reports refer to it; set quantity 0 instead."},
    },
)
def remove_gym_equipment(
    gym_id: int,
    equipment_type_id: int,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Remove equipment listed by mistake. Anything with reports stays, at quantity 0."""
    try:
        deleted = conn.execute(
            """
            DELETE FROM gym_equipment AS ge
             USING gyms AS g
             WHERE g.gym_id = ge.gym_id
               AND g.municipality_id = %s
               AND ge.gym_id = %s
               AND ge.equipment_type_id = %s
            RETURNING ge.gym_id
            """,
            (staff["municipality_id"], gym_id, equipment_type_id),
        ).fetchone()
    except psycopg.errors.ForeignKeyViolation:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Maintenance reports refer to this equipment, so it stays on record. "
            "Set its quantity to 0 to take it out of service.",
        ) from None
    if deleted is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gym equipment not found.")
    conn.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
