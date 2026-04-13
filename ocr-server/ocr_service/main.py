from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api.router import api_router
from .config import get_settings
from .exceptions import register_exception_handlers
from .utils.files import ensure_directory


def create_app() -> FastAPI:
    settings = get_settings()
    ensure_directory(settings.storage_dir)

    app = FastAPI(
        title="OCR Parser Service",
        version="1.0.0",
        description="HTTP service wrapper for PaddleOCR layout parsing.",
    )

    allow_all_origins = settings.cors_origins == ("*",)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=not allow_all_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    app.mount(
        settings.static_mount_path,
        StaticFiles(directory=str(settings.storage_dir)),
        name="storage",
    )

    register_exception_handlers(app)
    return app
