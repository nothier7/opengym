"""TEMPORARY local launcher for the staff routes, until Seat 5's app exists.

Seat 5: delete this file once the staff router is registered in the shared app.

Run from the repository root:
    .venv/bin/uvicorn api.staff.dev_app:app --reload
"""

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import router

load_dotenv()

app = FastAPI(title="OpenGym staff routes (dev only)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router)
