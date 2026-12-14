"""Seat 4: staff maintenance queue, resolution, equipment inventory, gym listings and review moderation."""

from . import equipment  # noqa: F401  (registers the inventory routes on router)
from . import listings  # noqa: F401  (registers the gym listing routes on router)
from . import moderation  # noqa: F401  (registers the review moderation routes on router)
from .routes import router

__all__ = ["router"]
