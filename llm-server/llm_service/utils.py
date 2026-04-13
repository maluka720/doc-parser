from __future__ import annotations

import json
from typing import Any

from .exceptions import ModelResponseError
from .schemas import ExtractDocumentRequest


def parse_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith('```'):
        cleaned = cleaned.strip('`')
        if cleaned.startswith('json'):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    for candidate in (cleaned, _slice_json_object(cleaned)):
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed

    raise ModelResponseError('Model response is not valid JSON.', detail=text)


def _slice_json_object(text: str) -> str | None:
    start = text.find('{')
    end = text.rfind('}')
    if start == -1 or end == -1 or end <= start:
        return None
    return text[start : end + 1]


def build_prompt_payload(request: ExtractDocumentRequest) -> dict[str, Any]:
    payload: dict[str, Any] = {
        'requestId': request.requestId,
        'filename': request.filename,
        'docTypeHint': request.docTypeHint,
    }

    if request.normalizedDocument is not None:
        payload['normalizedDocument'] = {
            'title': request.normalizedDocument.title,
            'docTypeHint': request.normalizedDocument.docTypeHint,
            'pages': [page.model_dump(mode='json') for page in request.normalizedDocument.pages],
            'blocks': [
                {
                    'id': block.id,
                    'pageNo': block.pageNo,
                    'type': block.type,
                    'text': _trim_text(block.text, 4000),
                    'html': _trim_text(block.html, 12000),
                    'imageRef': block.imageRef,
                    'bbox': block.bbox,
                    'order': block.order,
                    'score': block.score,
                    'source': block.source.model_dump(mode='json'),
                }
                for block in request.normalizedDocument.blocks
            ],
            'tables': [
                {
                    'id': table.id,
                    'pageNo': table.pageNo,
                    'html': _trim_text(table.html, 12000),
                    'bbox': table.bbox,
                    'order': table.order,
                    'score': table.score,
                    'source': table.source.model_dump(mode='json'),
                }
                for table in request.normalizedDocument.tables
            ],
        }

    if request.llmView is not None:
        payload['llmView'] = {
            'docTypeHint': request.llmView.docTypeHint,
            'title': request.llmView.title,
            'texts': [_trim_text(text, 4000) for text in request.llmView.texts],
            'tables': [_trim_text(table, 12000) for table in request.llmView.tables],
        }

    return payload


def collect_missing_fields(schema: dict[str, Any], fields: dict[str, Any]) -> list[str]:
    return sorted(_collect_missing_recursive(schema, fields, prefix=''))


def sanitize_fields_by_schema(schema: dict[str, Any], fields: Any) -> dict[str, Any]:
    sanitized = _sanitize_value(schema, fields)
    return sanitized if isinstance(sanitized, dict) else {}


def collect_schema_field_paths(schema: dict[str, Any]) -> set[str]:
    return set(_collect_schema_paths_recursive(schema, prefix=''))


def _collect_missing_recursive(schema: dict[str, Any], value: Any, *, prefix: str) -> list[str]:
    properties = schema.get('properties') or {}
    if not isinstance(properties, dict):
        return []

    missing: list[str] = []
    current_value = value if isinstance(value, dict) else {}
    for key, sub_schema in properties.items():
        field_path = f'{prefix}.{key}' if prefix else key
        field_value = current_value.get(key)
        sub_properties = (sub_schema or {}).get('properties') if isinstance(sub_schema, dict) else None
        if isinstance(sub_properties, dict) and sub_properties:
            missing.extend(_collect_missing_recursive(sub_schema, field_value, prefix=field_path))
            continue
        if field_value in (None, '', [], {}):
            missing.append(field_path)
    return missing


def _collect_schema_paths_recursive(schema: dict[str, Any], *, prefix: str) -> list[str]:
    properties = schema.get('properties') or {}
    if not isinstance(properties, dict):
        return [prefix] if prefix else []

    paths: list[str] = []
    for key, sub_schema in properties.items():
        field_path = f'{prefix}.{key}' if prefix else key
        sub_properties = (sub_schema or {}).get('properties') if isinstance(sub_schema, dict) else None
        if isinstance(sub_properties, dict) and sub_properties:
            paths.extend(_collect_schema_paths_recursive(sub_schema, prefix=field_path))
        else:
            paths.append(field_path)
    return paths


def _sanitize_value(schema: dict[str, Any], value: Any) -> Any:
    properties = schema.get('properties') or {}
    if isinstance(properties, dict) and properties:
        current_value = value if isinstance(value, dict) else {}
        return {key: _sanitize_value(sub_schema, current_value.get(key)) for key, sub_schema in properties.items()}

    schema_type = schema.get('type')
    allowed_types = schema_type if isinstance(schema_type, list) else [schema_type]
    normalized_types = {str(item).lower() for item in allowed_types if item}

    if 'array' in normalized_types:
        if not isinstance(value, list):
            return []
        item_schema = schema.get('items') if isinstance(schema.get('items'), dict) else {'type': ['string', 'null']}
        sanitized_items = [_sanitize_value(item_schema, item) for item in value]
        return [item for item in sanitized_items if item not in (None, '', [], {})]

    if value in (None, ''):
        return None

    if 'string' in normalized_types or not normalized_types:
        text = str(value).strip()
        return text or None

    if 'integer' in normalized_types:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value
        try:
            return int(str(value).strip())
        except (TypeError, ValueError):
            return None

    if 'number' in normalized_types:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return value
        try:
            return float(str(value).strip())
        except (TypeError, ValueError):
            return None

    if 'boolean' in normalized_types:
        if isinstance(value, bool):
            return value
        lowered = str(value).strip().lower()
        if lowered in {'true', '1', 'yes', 'y'}:
            return True
        if lowered in {'false', '0', 'no', 'n'}:
            return False
        return None

    return value


def _trim_text(value: Any, max_chars: int) -> Any:
    if value is None:
        return None
    text = str(value)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + '...'
