from __future__ import annotations

from typing import Any

import httpx

from ..config import Settings
from ..exceptions import ConfigurationError, UpstreamServiceError


class LLMExtractionClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def extract_document(
        self,
        *,
        request_id: str,
        filename: str,
        normalized_document: dict[str, Any],
        llm_view: dict[str, Any],
        preset: str | None = None,
        include_raw_model_text: bool = False,
    ) -> dict[str, Any]:
        if not self.settings.llm_api_url:
            raise ConfigurationError('LLM_API_URL is missing. Please configure it before extraction.')

        payload = {
            'requestId': request_id,
            'filename': filename,
            'docTypeHint': normalized_document.get('docTypeHint') or llm_view.get('docTypeHint') or 'general_document',
            'preset': preset or self.settings.llm_default_preset or 'auto',
            'normalizedDocument': normalized_document,
            'llmView': llm_view,
            'includeRawModelText': include_raw_model_text,
        }

        try:
            async with httpx.AsyncClient(timeout=self.settings.llm_request_timeout_seconds) as client:
                response = await client.post(
                    f"{self.settings.llm_api_url.rstrip('/')}/documents/extract",
                    json=payload,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise UpstreamServiceError('LLM extraction request timed out.', detail=str(exc)) from exc
        except httpx.HTTPStatusError as exc:
            raise UpstreamServiceError('LLM extraction returned a non-success status code.', detail=self._extract_error_detail(exc.response)) from exc
        except httpx.RequestError as exc:
            raise UpstreamServiceError('Failed to connect to llm-server.', detail=str(exc)) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise UpstreamServiceError('llm-server response is not valid JSON.', detail=response.text) from exc

        if not isinstance(data, dict):
            raise UpstreamServiceError('llm-server response is not a JSON object.', detail=data)
        return data

    @staticmethod
    def _extract_error_detail(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return response.text
