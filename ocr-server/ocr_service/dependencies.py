from __future__ import annotations

from .clients import LLMExtractionClient, PaddleOCRClient
from .config import Settings, get_settings
from .services.document_parser import DocumentParserService


def get_app_settings() -> Settings:
    return get_settings()


def get_document_parser_service() -> DocumentParserService:
    settings = get_settings()
    paddle_client = PaddleOCRClient(settings)
    llm_client = LLMExtractionClient(settings)
    return DocumentParserService(settings=settings, client=paddle_client, llm_client=llm_client)
