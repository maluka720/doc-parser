from __future__ import annotations

from fastapi import APIRouter

from ...config import get_settings
from ...schemas.response import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse, summary="Health check")
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="ocr-parser-service",
        provider="paddleocr",
        tokenConfigured=bool(settings.paddle_api_token),
        storageDir=str(settings.storage_dir),
    )
