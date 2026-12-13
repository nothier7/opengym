"""Staff gym listings for their own municipality.

POST  /api/staff/gyms            register a gym in your municipality
PATCH /api/staff/gyms/{gym_id}   edit its name, address, map location,
                                 accessibility notes or photo

GET /api/staff/gyms (in equipment.py) lists the same fields for the edit form.

The municipality always comes from the signed-in account and can never be sent
or changed. As with the queue and inventory, a gym in another municipality is
reported as 404, the same as a missing gym. There is no delete: reviews and
maintenance history stay attached to the gym.
"""

from typing import Annotated
from urllib.parse import urlsplit

import psycopg
from fastapi import Depends, HTTPException, status
from psycopg import sql
from pydantic import (
    AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator,
)

from .db import get_conn
from .deps import get_current_staff
from .routes import router


def _photo_url(value: str | None) -> str | None:
    """Blank clears the photo. Otherwise only absolute http(s) links are stored."""
    if value is None or not value.strip():
        return None
    value = value.strip()
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("Use a full http:// or https:// image link.")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Accessibility = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Latitude = Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]
PhotoUrl = Annotated[Annotated[str, StringConstraints(max_length=2048)] | None,
                     AfterValidator(_photo_url)]


class GymListing(BaseModel):
    gym_id: int
    name: str
    address: str
    latitude: float
    longitude: float
    accessibility_info: str
    photo_url: str | None


class GymListingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name
    address: Address
    latitude: Latitude
    longitude: Longitude
    accessibility_info: Accessibility = ""
    photo_url: PhotoUrl = None


class GymListingUpdate(BaseModel):
    """Send only the fields to change. photo_url may be null to remove the photo."""

    model_config = ConfigDict(extra="forbid")
    name: Name | None = None
    address: Address | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    accessibility_info: Accessibility | None = None
    photo_url: PhotoUrl = None

    @model_validator(mode="after")
    def something_to_change(self):
        if not self.model_fields_set:
            raise ValueError("Send at least one field to change.")
        required = self.model_fields_set - {"photo_url"}
        if missing := sorted(f for f in required if getattr(self, f) is None):
            raise ValueError(f"{', '.join(missing)} cannot be empty.")
        return self


_RETURNING = sql.SQL(
    "RETURNING gym_id, name, address, latitude, longitude, accessibility_info, photo_url"
)


@router.post(
    "/gyms",
    response_model=GymListing,
    status_code=status.HTTP_201_CREATED,
    responses={422: {"description": "Missing or invalid listing details."}},
)
def register_gym(
    body: GymListingIn,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Register a gym in the staff member's municipality."""
    created = conn.execute(
        sql.SQL("""
            INSERT INTO gyms (municipality_id, name, address, latitude, longitude,
                              accessibility_info, photo_url)
            VALUES (%(municipality_id)s, %(name)s, %(address)s, %(latitude)s, %(longitude)s,
                    %(accessibility_info)s, %(photo_url)s)
            {}""").format(_RETURNING),
        {**body.model_dump(), "municipality_id": staff["municipality_id"]},
    ).fetchone()
    conn.commit()
    return created


@router.patch(
    "/gyms/{gym_id}",
    response_model=GymListing,
    responses={404: {"description": "No such gym in your municipality."}},
)
def update_gym(
    gym_id: int,
    body: GymListingUpdate,
    staff: dict = Depends(get_current_staff),
    conn: psycopg.Connection = Depends(get_conn),
):
    """Edit a listing you manage. Only the fields sent are changed."""
    changes = body.model_dump(include=body.model_fields_set)
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(field), sql.Placeholder(field))
        for field in changes
    )
    updated = conn.execute(
        sql.SQL("""
            UPDATE gyms SET {}
             WHERE gym_id = %(gym_id)s AND municipality_id = %(municipality_id)s
            {}""").format(assignments, _RETURNING),
        {**changes, "gym_id": gym_id, "municipality_id": staff["municipality_id"]},
    ).fetchone()
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gym not found.")
    conn.commit()
    return updated
