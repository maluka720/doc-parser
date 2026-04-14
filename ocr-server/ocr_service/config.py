from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]


def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        cleaned_value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key.strip(), cleaned_value)


def _parse_csv(raw_value: str) -> tuple[str, ...]:
    items = tuple(item.strip() for item in raw_value.split(',') if item.strip())
    return items or ('*',)


def _parse_bool(raw_value: str | None, default: bool) -> bool:
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {'1', 'true', 'yes', 'on'}


_load_env_file(BASE_DIR / ".env.local")
_load_env_file(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = 'ocr-parser-service'
    api_prefix: str = os.getenv('OCR_API_PREFIX', '/api/v1')
    app_host: str = os.getenv('OCR_APP_HOST', '0.0.0.0')
    app_port: int = int(os.getenv('OCR_APP_PORT', '8000'))
    paddle_api_url: str = os.getenv('PADDLE_OCR_API_URL', 'https://s94528r9bfx1o509.aistudio-app.com/layout-parsing')
    paddle_api_token: str = os.getenv('PADDLE_OCR_API_TOKEN', '')
    request_timeout_seconds: float = float(os.getenv('OCR_REQUEST_TIMEOUT_SECONDS', '120'))
    asset_download_timeout_seconds: float = float(os.getenv('OCR_ASSET_DOWNLOAD_TIMEOUT_SECONDS', '60'))
    max_upload_size_mb: int = int(os.getenv('OCR_MAX_UPLOAD_SIZE_MB', '25'))
    storage_dir: Path = Path(os.getenv('OCR_STORAGE_DIR', str(BASE_DIR / 'storage'))).resolve()
    static_mount_path: str = os.getenv('OCR_STATIC_MOUNT_PATH', '/static')
    persist_assets_by_default: bool = _parse_bool(os.getenv('OCR_PERSIST_ASSETS', 'true'), default=True)
    llm_api_url: str = os.getenv('LLM_API_URL', 'http://127.0.0.1:8100/api/v1')
    llm_request_timeout_seconds: float = float(os.getenv('LLM_REQUEST_TIMEOUT_SECONDS', '180'))
    extract_fields_by_default: bool = _parse_bool(os.getenv('OCR_EXTRACT_FIELDS', 'true'), default=True)
    llm_default_preset: str | None = (os.getenv('OCR_LLM_PRESET', 'auto').strip() or None)
    include_raw_model_text_by_default: bool = _parse_bool(os.getenv('OCR_INCLUDE_RAW_MODEL_TEXT', 'false'), default=False)
    cors_origins: tuple[str, ...] = field(default_factory=lambda: _parse_csv(os.getenv('OCR_CORS_ORIGINS', '*')))

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
