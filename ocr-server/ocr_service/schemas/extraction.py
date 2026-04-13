from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ExtractionResult(BaseModel):
    requestId: str | None = None
    filename: str | None = None
    docTypeHint: str = 'general_document'
    preset: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    missingFields: list[str] = Field(default_factory=list)
    reasoningSummary: str | None = None
    rawModelText: str | None = None
