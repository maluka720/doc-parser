from __future__ import annotations

import os

import uvicorn

from llm_service.main import create_app

app = create_app()


if __name__ == "__main__":
    host = os.getenv("LLM_APP_HOST", "0.0.0.0")
    port = int(os.getenv("LLM_APP_PORT", "8100"))
    reload_enabled = os.getenv("LLM_APP_RELOAD", "false").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    uvicorn.run("app:app", host=host, port=port, reload=reload_enabled)
