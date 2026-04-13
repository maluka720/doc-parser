from __future__ import annotations

from typing import Any

import httpx

from ..config import Settings
from ..exceptions import ConfigurationError, UpstreamServiceError
from ..schemas.request import ParseOptions
from ..utils.files import UploadedDocument, to_base64


class PaddleOCRClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def parse_document(
        self,
        document: UploadedDocument,
        options: ParseOptions,
    ) -> dict[str, Any]:
        if not self.settings.paddle_api_token:
            raise ConfigurationError(
                "PADDLE_OCR_API_TOKEN is missing. Please configure it before parsing."
            )

        payload = {
            "file": to_base64(document.file_bytes),
            "fileType": document.file_type,
            "useDocOrientationClassify": options.use_doc_orientation_classify,
            "useDocUnwarping": options.use_doc_unwarping,
            "useChartRecognition": options.use_chart_recognition,
        }
        headers = {
            "Authorization": f"token {self.settings.paddle_api_token}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.request_timeout_seconds
            ) as client:
                response = await client.post(
                    self.settings.paddle_api_url,
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise UpstreamServiceError(
                "PaddleOCR request timed out.",
                detail=str(exc),
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise UpstreamServiceError(
                "PaddleOCR returned a non-success status code.",
                detail=self._extract_error_detail(exc.response),
            ) from exc
        except httpx.RequestError as exc:
            raise UpstreamServiceError(
                "Failed to connect to PaddleOCR service.",
                detail=str(exc),
            ) from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise UpstreamServiceError(
                "PaddleOCR response is not valid JSON.",
                detail=response.text,
            ) from exc

        result = data.get("result")
        if result is None:
            raise UpstreamServiceError(
                "PaddleOCR response does not contain a result field.",
                detail=data,
            )
        return result

    async def download_binary(self, url: str) -> bytes:
        try:
            async with httpx.AsyncClient(
                timeout=self.settings.asset_download_timeout_seconds
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise UpstreamServiceError(
                "Timed out while downloading OCR asset.",
                detail={"url": url, "error": str(exc)},
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise UpstreamServiceError(
                "OCR asset download returned a non-success status code.",
                detail={
                    "url": url,
                    "response": self._extract_error_detail(exc.response),
                },
            ) from exc
        except httpx.RequestError as exc:
            raise UpstreamServiceError(
                "Failed to download OCR asset.",
                detail={"url": url, "error": str(exc)},
            ) from exc

        return response.content

    @staticmethod
    def _extract_error_detail(response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError:
            return response.text
