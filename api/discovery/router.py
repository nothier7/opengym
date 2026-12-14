"""Public gym discovery: list, filter, sort by distance and read one gym.

Every query runs through ``get_conn``, which ``api.main.use_database`` points
at the configured database (Supabase with ``OPENGYM_SCHEMA``, Compose or local),
so filtering and distance work the same in every deployment.
"""

from fastapi import APIRouter, Depends, HTTPException, Query

from api.staff.db import get_conn

router = APIRouter(prefix="/api", tags=["discovery"])
COLUMNS = "g.gym_id, g.name, g.address, g.latitude, g.longitude"
# Average rating and review count for each gym in the list (Seat 1).
# Reviews hidden by staff moderation (Seat 4) don't count.
RATING = """
    (SELECT ROUND(AVG(r.rating)::numeric, 1)::float8
       FROM reviews AS r WHERE r.gym_id = g.gym_id AND r.hidden_at IS NULL) AS average_rating,
    (SELECT COUNT(*)::integer
       FROM reviews AS r WHERE r.gym_id = g.gym_id AND r.hidden_at IS NULL) AS review_count
"""

# Great-circle distance in kilometres (haversine) from %(lat)s, %(lng)s.
DISTANCE_KM = """
    6371.0 * 2 * asin(sqrt(
        power(sin(radians(g.latitude::float8 - %(lat)s) / 2), 2)
        + cos(radians(%(lat)s)) * cos(radians(g.latitude::float8))
          * power(sin(radians(g.longitude::float8 - %(lng)s) / 2), 2)
    ))
"""


@router.get("/equipment-types")
def equipment_types(conn=Depends(get_conn)):
    """Equipment types that are in service at one or more gyms, for the filter."""
    return conn.execute(
        """
        SELECT e.equipment_type_id, e.name, e.category
          FROM equipment_types AS e
         WHERE EXISTS (SELECT 1 FROM gym_equipment AS ge
                        WHERE ge.equipment_type_id = e.equipment_type_id
                          AND ge.quantity > 0)
         ORDER BY e.category, e.name
        """
    ).fetchall()


@router.get("/gyms")
def gyms(
    equipment_type_id: int | None = Query(default=None, ge=1),
    category: str | None = Query(default=None, min_length=1, max_length=50),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    conn=Depends(get_conn),
):
    """Gyms with their average rating and review count, optionally only those with
    in-service equipment of a type or category, and sorted nearest first (with
    ``distance_km``) when given lat and lng."""
    if (lat is None) != (lng is None):
        raise HTTPException(422, "Send both lat and lng, or neither.")

    params = {"type": equipment_type_id, "category": category, "lat": lat, "lng": lng}
    where = []
    if equipment_type_id is not None:
        where.append("""EXISTS (SELECT 1 FROM gym_equipment AS ge
                                 WHERE ge.gym_id = g.gym_id
                                   AND ge.equipment_type_id = %(type)s
                                   AND ge.quantity > 0)""")
    if category is not None:
        where.append("""EXISTS (SELECT 1 FROM gym_equipment AS ge
                                  JOIN equipment_types AS e USING (equipment_type_id)
                                 WHERE ge.gym_id = g.gym_id
                                   AND lower(e.category) = lower(%(category)s)
                                   AND ge.quantity > 0)""")

    near = lat is not None
    query = f"SELECT {COLUMNS}, {RATING}"
    if near:
        query += f", round(({DISTANCE_KM})::numeric, 1)::float8 AS distance_km"
    query += " FROM gyms AS g"
    if where:
        query += " WHERE " + " AND ".join(where)
    query += " ORDER BY distance_km, g.gym_id" if near else " ORDER BY g.name, g.gym_id"
    return conn.execute(query, params).fetchall()


@router.get("/gyms/{gym_id}")
def gym_detail(gym_id: int, conn=Depends(get_conn)):
    gym = conn.execute(
        f"SELECT {COLUMNS}, g.accessibility_info, g.photo_url FROM gyms AS g WHERE g.gym_id = %s", (gym_id,)
    ).fetchone()
    if gym is None:
        raise HTTPException(404, "Gym not found.")
    gym["equipment"] = conn.execute(
        """
        SELECT equipment_type_id, name, category, quantity, condition_status
          FROM gym_equipment JOIN equipment_types USING (equipment_type_id)
         WHERE gym_id = %s
         ORDER BY equipment_type_id
        """,
        (gym_id,),
    ).fetchall()
    return gym
