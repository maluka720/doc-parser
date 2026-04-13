from __future__ import annotations

from typing import Any

from openai import OpenAI

from .config import Settings
from .exceptions import ConfigurationError, ModelResponseError, UpstreamServiceError, ValidationError
from .presets import resolve_preset
from .prompts import build_messages
from .schemas import ExtractDocumentRequest, ExtractDocumentResponse
from .utils import collect_missing_fields, collect_schema_field_paths, parse_json_object, sanitize_fields_by_schema


class LLMExtractionService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = (
            OpenAI(
                api_key=settings.dashscope_api_key,
                base_url=settings.qwen_base_url,
                timeout=settings.qwen_request_timeout_seconds,
            )
            if settings.dashscope_api_key
            else None
        )

    def extract_document(self, request: ExtractDocumentRequest) -> ExtractDocumentResponse:
        if not self.settings.dashscope_api_key or self.client is None:
            raise ConfigurationError('DASHSCOPE_API_KEY is missing. Please configure it before extraction.')

        preset_name, resolved_schema, preset_instructions, field_rules = self._resolve_schema(request)
        messages = build_messages(
            request,
            preset_name=preset_name,
            field_schema=resolved_schema,
            field_rules=field_rules,
            preset_instructions=preset_instructions,
        )
        raw_model_text = self._call_model(messages)
        parsed = parse_json_object(raw_model_text)

        raw_fields = parsed.get('fields')
        if not isinstance(raw_fields, dict):
            raise ModelResponseError('Model response does not contain a valid fields object.', detail=parsed)
        fields = sanitize_fields_by_schema(resolved_schema, raw_fields)

        schema_paths = collect_schema_field_paths(resolved_schema)
        model_missing = parsed.get('missingFields') or []
        if not isinstance(model_missing, list):
            model_missing = []
        normalized_model_missing = {str(item).strip() for item in model_missing if str(item).strip() in schema_paths}
        missing_fields = sorted(normalized_model_missing | set(collect_missing_fields(resolved_schema, fields)))

        reasoning_summary = parsed.get('reasoningSummary')
        if reasoning_summary is not None and not isinstance(reasoning_summary, str):
            reasoning_summary = str(reasoning_summary)

        resolved_doc_type = (
            request.docTypeHint
            or (request.normalizedDocument.docTypeHint if request.normalizedDocument else None)
            or (request.llmView.docTypeHint if request.llmView else None)
            or 'general_document'
        )

        return ExtractDocumentResponse(
            requestId=request.requestId,
            filename=request.filename,
            docTypeHint=resolved_doc_type,
            preset=preset_name,
            fields=fields,
            missingFields=missing_fields,
            reasoningSummary=reasoning_summary,
            rawModelText=raw_model_text if request.includeRawModelText else None,
        )

    def _resolve_schema(self, request: ExtractDocumentRequest) -> tuple[str, dict[str, Any], str | None, list[dict[str, Any]]]:
        if request.fieldSchema is not None:
            if not isinstance(request.fieldSchema, dict):
                raise ValidationError('fieldSchema must be a JSON object.')
            return 'custom', request.fieldSchema, request.instructions, []
        return resolve_preset(
            request.preset,
            request.docTypeHint
            or (request.normalizedDocument.docTypeHint if request.normalizedDocument else None)
            or (request.llmView.docTypeHint if request.llmView else None),
        )

    def _call_model(self, messages: list[dict[str, str]]) -> str:
        if self.client is None:
            raise ConfigurationError('DASHSCOPE_API_KEY is missing. Please configure it before extraction.')

        try:
            completion = self.client.chat.completions.create(
                model=self.settings.qwen_model,
                messages=messages,
                temperature=self.settings.qwen_temperature,
                extra_body={'enable_thinking': self.settings.qwen_enable_thinking},
            )
        except Exception as exc:  # noqa: BLE001
            raise UpstreamServiceError('Failed to call Qwen model.', detail=str(exc)) from exc

        choice = completion.choices[0] if completion.choices else None
        if choice is None or choice.message is None:
            raise ModelResponseError('Model response does not contain any choice.', detail=str(completion))

        content = choice.message.content
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            text_parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get('type') == 'text':
                    text_parts.append(str(item.get('text') or ''))
                elif hasattr(item, 'text'):
                    text_parts.append(str(getattr(item, 'text') or ''))
            if text_parts:
                return ''.join(text_parts)

        raise ModelResponseError('Model response content is empty.', detail=str(completion))
