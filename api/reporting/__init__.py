from .routes import router

__all__ = ["router"]

from .analytics import router as analytics

router.include_router(analytics)
