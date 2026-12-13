from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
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
app.dependency_overrides[resident_deps.get_conn] = get_conn
app.dependency_overrides[reporting_deps.get_current_user] = current_user
app.dependency_overrides[reporting_deps.get_conn] = get_conn

for router in (accounts, discovery, resident, staff, reporting, campaigns):
    app.include_router(router)

dist = Path(__file__).resolve().parents[1] / "web/dist"
if (dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
