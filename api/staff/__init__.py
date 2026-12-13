"""Seat 4: staff maintenance queue, resolution and equipment inventory routes."""

from . import equipment  # noqa: F401  (registers the inventory routes on router)
from .routes import router

__all__ = ["router"]
