from __future__ import annotations

from fastapi import APIRouter

from ..config import get_settings
from .routes.health import router as health_router
from .routes.ocr import router as ocr_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(ocr_router, prefix=get_settings().api_prefix)
