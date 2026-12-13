import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles

load_dotenv()

from api.auth.router import current_user, router as accounts
from api.discovery.router import router as discovery
from api.reporting import deps as reporting_deps, router as reporting
from api.reporting.campaigns import router as campaigns
from api.resident import deps as resident_deps, router as resident
from api.staff import deps as staff_deps, router as staff
from api.staff.db import get_conn

app = FastAPI(title="OpenGym")
# Neither feature's development identity is honored in this app.
app.dependency_overrides[resident_deps.get_current_user] = current_user
app.dependency_overrides[staff_deps.get_current_user] = current_user
app.dependency_overrides[reporting_deps.get_current_user] = current_user


def use_database(provider):
    for dependency in (get_conn, resident_deps.get_conn, reporting_deps.get_conn):
        app.dependency_overrides[dependency] = provider


use_database(get_conn)

for router in (accounts, discovery, resident, staff, reporting, campaigns):
    app.include_router(router)


@app.get("/healthz", include_in_schema=False)
def health(conn=Depends(get_conn)):
    conn.execute("SELECT gym_id FROM gyms LIMIT 1")
    return {"status": "ok"}


build = os.getenv("OPENGYM_WEB_DIST", "dist")
if build not in {"dist", "dist-live", "dist-supabase"}:
    raise RuntimeError("Unknown web build directory.")
dist = Path(__file__).resolve().parents[1] / "web" / build
if (dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
