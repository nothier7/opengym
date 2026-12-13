from fastapi import APIRouter, Depends, HTTPException

from api.staff.db import get_conn

router = APIRouter(prefix="/api/gyms", tags=["discovery"])
COLUMNS = "gym_id, name, address, latitude, longitude"


@router.get("")
def gyms(conn=Depends(get_conn)):
    return conn.execute(f"SELECT {COLUMNS} FROM gyms ORDER BY name, gym_id").fetchall()


@router.get("/{gym_id}")
def gym_detail(gym_id: int, conn=Depends(get_conn)):
    gym = conn.execute(
        f"SELECT {COLUMNS}, accessibility_info, photo_url FROM gyms WHERE gym_id = %s", (gym_id,)
    ).fetchone()
    if gym is None:
        raise HTTPException(404, "Gym not found.")
    gym["equipment"] = conn.execute(
        """
        SELECT equipment_type_id, name, quantity, condition_status
          FROM gym_equipment JOIN equipment_types USING (equipment_type_id)
         WHERE gym_id = %s
         ORDER BY equipment_type_id
        """,
        (gym_id,),
    ).fetchall()
    return gym
