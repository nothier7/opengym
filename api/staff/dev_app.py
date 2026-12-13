"""TEMPORARY local launcher for the staff routes, until Seat 5's app exists.

Seat 5: delete this file once the staff router is registered in the shared app.

Run from the repository root:
    .venv/bin/uvicorn api.staff.dev_app:app --reload
"""

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import router

load_dotenv()
# Dev only: act as the seeded staff account unless told otherwise.
os.environ.setdefault("OPENGYM_DEV_USER_ID", "3")

app = FastAPI(title="OpenGym staff routes (dev only)")
app.add_middleware(
    CORSMiddleware,
    # Comma-separated override, e.g. when Vite runs on another port.
    allow_origins=os.environ.get(
        "OPENGYM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router)
