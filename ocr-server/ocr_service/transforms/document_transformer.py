from __future__ import annotations

from typing import Any

from ..schemas.document import LLMDocumentView, NormalizedDocument
from .normalize import OCRDocumentNormalizer
from .transform import DocumentViewTransformer


class DocumentTransformer:
    """Compatibility facade that runs normalize -> transform in sequence."""

    def __init__(self) -> None:
        self.normalizer = OCRDocumentNormalizer()
        self.view_transformer = DocumentViewTransformer()

    def normalize(self, payload: dict[str, Any]) -> NormalizedDocument:
        return self.normalizer.normalize(payload)

    def transform(self, payload: dict[str, Any] | NormalizedDocument) -> tuple[NormalizedDocument, LLMDocumentView]:
        document = payload if isinstance(payload, NormalizedDocument) else self.normalize(payload)
        return self.view_transformer.transform(document)
