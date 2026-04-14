from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]


def _load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        cleaned_value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key.strip(), cleaned_value)


def _parse_bool(raw_value: str | None, default: bool) -> bool:
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


_load_env_file(BASE_DIR / ".env.local")
_load_env_file(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = 'llm-extraction-service'
    api_prefix: str = os.getenv('LLM_API_PREFIX', '/api/v1')
    app_host: str = os.getenv('LLM_APP_HOST', '0.0.0.0')
    app_port: int = int(os.getenv('LLM_APP_PORT', '8100'))
    dashscope_api_key: str = os.getenv('DASHSCOPE_API_KEY', '')
    qwen_base_url: str = os.getenv('QWEN_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
    qwen_model: str = os.getenv('QWEN_MODEL', 'qwen3-max')
    qwen_enable_thinking: bool = _parse_bool(os.getenv('QWEN_ENABLE_THINKING', 'false'), default=False)
    qwen_temperature: float = float(os.getenv('QWEN_TEMPERATURE', '0.1'))
    qwen_request_timeout_seconds: float = float(os.getenv('QWEN_REQUEST_TIMEOUT_SECONDS', '120'))
    rules_dir: Path = Path(os.getenv('LLM_RULES_DIR', str(BASE_DIR.parent / 'rules'))).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
