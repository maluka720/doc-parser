from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .document import LLMDocumentView, NormalizedDocument
from .extraction import ExtractionResult


class AssetLink(BaseModel):
    name: str
    sourceUrl: str
    localPath: str | None = None
    publicUrl: str | None = None
    downloadError: str | None = None


class ParsedPage(BaseModel):
    pageIndex: int
    markdownText: str
    markdownFilePath: str | None = None
    markdownFileUrl: str | None = None
    markdownImages: list[AssetLink] = Field(default_factory=list)
    outputImages: list[AssetLink] = Field(default_factory=list)


class ParseMeta(BaseModel):
    provider: str
    elapsedMs: int
    pageCount: int
    persistedAssets: bool
    storageDir: str | None = None


class ErrorResponse(BaseModel):
    errorCode: str
    message: str
    detail: Any | None = None


class ParseDocumentResponse(BaseModel):
    requestId: str
    filename: str
    fileType: int
    contentType: str | None = None
    pages: list[ParsedPage]
    meta: ParseMeta
    normalizedDocument: NormalizedDocument | None = None
    llmView: LLMDocumentView | None = None
    extractionResult: ExtractionResult | None = None
    extractionError: ErrorResponse | None = None
    rawResult: dict[str, Any] | None = None


class HealthResponse(BaseModel):
    status: str
    service: str
    provider: str
    tokenConfigured: bool
    storageDir: str
