"""TEMPORARY local launcher until Seat 5's app exists. Delete once registered.

Run from the repository root:
    uvicorn api.reporting.dev_app:app --reload
"""

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import router
from .campaigns import router as campaigns

load_dotenv()
# Dev only: act as the seeded staff account unless told otherwise.
os.environ.setdefault("OPENGYM_DEV_USER_ID", "3")

app = FastAPI(title="OpenGym reporting routes (dev only)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get(
        "OPENGYM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_methods=["GET"],
    allow_headers=["Authorization"],
)
app.include_router(router)
app.include_router(campaigns)
