from __future__ import annotations

from fastapi import APIRouter, FastAPI

from .config import get_settings
from .exceptions import register_exception_handlers
from .presets import list_preset_names
from .schemas import ExtractDocumentRequest, ExtractDocumentResponse, HealthResponse
from .service import LLMExtractionService


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title='LLM Extraction Service',
        version='1.0.0',
        description='Structured field extraction service powered by Qwen.',
    )

    router = APIRouter(prefix=settings.api_prefix)
    service = LLMExtractionService(settings)

    @app.get('/health', response_model=HealthResponse, tags=['health'])
    def health() -> HealthResponse:
        return HealthResponse(
            status='ok',
            service=settings.app_name,
            provider='qwen',
            model=settings.qwen_model,
            tokenConfigured=bool(settings.dashscope_api_key),
            presets=list_preset_names(),
        )

    @router.get('/presets', response_model=list[str], tags=['presets'])
    def list_presets() -> list[str]:
        return list_preset_names()

    @router.post('/documents/extract', response_model=ExtractDocumentResponse, tags=['extract'])
    def extract_document(request: ExtractDocumentRequest) -> ExtractDocumentResponse:
        return service.extract_document(request)

    app.include_router(router)
    register_exception_handlers(app)
    return app
