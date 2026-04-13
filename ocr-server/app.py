from __future__ import annotations

import os

import uvicorn

from ocr_service.main import create_app

app = create_app()


if __name__ == "__main__":
    host = os.getenv("OCR_APP_HOST", "0.0.0.0")
    port = int(os.getenv("OCR_APP_PORT", "8000"))
    reload_enabled = os.getenv("OCR_APP_RELOAD", "false").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    uvicorn.run("app:app", host=host, port=port, reload=reload_enabled)
