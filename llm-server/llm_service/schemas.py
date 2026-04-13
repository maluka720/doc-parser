from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class DocumentSourceRef(BaseModel):
    rawBlockId: str | None = None
    rawBlockLabel: str | None = None
    groupId: int | None = None
    polygonPoints: list[list[float]] = Field(default_factory=list)


class NormalizedPage(BaseModel):
    pageNo: int
    width: int | None = None
    height: int | None = None
    title: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NormalizedBlock(BaseModel):
    id: str
    pageNo: int
    type: Literal['title', 'text', 'table', 'image', 'header', 'footer', 'other']
    text: str | None = None
    html: str | None = None
    imageRef: str | None = None
    bbox: list[int] = Field(default_factory=list)
    order: int
    score: float | None = None
    source: DocumentSourceRef


class NormalizedTable(BaseModel):
    id: str
    pageNo: int
    html: str
    bbox: list[int] = Field(default_factory=list)
    order: int
    score: float | None = None
    source: DocumentSourceRef


class NormalizedDocument(BaseModel):
    title: str | None = None
    docTypeHint: str = 'general_document'
    pages: list[NormalizedPage] = Field(default_factory=list)
    blocks: list[NormalizedBlock] = Field(default_factory=list)
    tables: list[NormalizedTable] = Field(default_factory=list)


class LLMDocumentView(BaseModel):
    docTypeHint: str = 'general_document'
    title: str | None = None
    texts: list[str] = Field(default_factory=list)
    tables: list[str] = Field(default_factory=list)


class ExtractDocumentRequest(BaseModel):
    requestId: str | None = None
    filename: str | None = None
    docTypeHint: str | None = None
    normalizedDocument: NormalizedDocument | None = None
    llmView: LLMDocumentView | None = None
    preset: str | None = 'auto'
    fieldSchema: dict[str, Any] | None = None
    instructions: str | None = None
    includeRawModelText: bool = False

    @model_validator(mode='after')
    def validate_payload(self) -> 'ExtractDocumentRequest':
        if self.normalizedDocument is None and self.llmView is None:
            raise ValueError('normalizedDocument or llmView is required.')
        return self


class ExtractDocumentResponse(BaseModel):
    requestId: str | None = None
    filename: str | None = None
    docTypeHint: str = 'general_document'
    preset: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    missingFields: list[str] = Field(default_factory=list)
    reasoningSummary: str | None = None
    rawModelText: str | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    provider: str
    model: str
    tokenConfigured: bool
    presets: list[str] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    errorCode: str
    message: str
    detail: Any | None = None
