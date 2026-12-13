"""TEMPORARY local launcher for the resident routes, until Seat 5's app exists.

Seat 5: delete this file once the resident router is registered in the shared app.

Run from the repository root, with DATABASE_URL in .env:
    uvicorn api.resident.dev_app:app --reload --port 8001

Port 8001 so it can run next to the staff launcher on 8000.
"""

from __future__ import annotations

import os

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .deps import get_conn
from .router import router

load_dotenv()
# Dev only: turn on the X-Dev-User-Id test header unless told otherwise.
os.environ.setdefault("OPENGYM_DEV_AUTH", "1")

app = FastAPI(title="OpenGym resident routes (dev only)")
app.add_middleware(
    CORSMiddleware,
    # Comma-separated override, e.g. when Vite runs on another port.
    allow_origins=os.environ.get(
        "OPENGYM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type", "X-Dev-User-Id"],
)
app.include_router(router)


# TEMPORARY stand-in for Seat 2's gym detail route (api/discovery doesn't exist
# yet), so the report form can load a gym's equipment list. Never ships.
@app.get("/api/gyms/{gym_id}", include_in_schema=False)
def dev_gym_detail(gym_id: int, conn: psycopg.Connection = Depends(get_conn)):
    gym = conn.execute(
        """SELECT gym_id, name, address, latitude, longitude, accessibility_info
             FROM gyms WHERE gym_id = %s""",
        (gym_id,),
    ).fetchone()
    if gym is None:
        raise HTTPException(404, f"Gym {gym_id} was not found.")
    gym["equipment"] = conn.execute(
        """SELECT ge.equipment_type_id, e.name, ge.quantity, ge.condition_status
             FROM gym_equipment ge
             JOIN equipment_types e USING (equipment_type_id)
            WHERE ge.gym_id = %s
            ORDER BY e.name""",
        (gym_id,),
    ).fetchall()
    return gym
