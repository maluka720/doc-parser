from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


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
    metadata: dict[str, object] = Field(default_factory=dict)


class NormalizedBlock(BaseModel):
    id: str
    pageNo: int
    type: Literal["title", "text", "table", "image", "header", "footer", "other"]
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
    docTypeHint: str = "general_document"
    pages: list[NormalizedPage] = Field(default_factory=list)
    blocks: list[NormalizedBlock] = Field(default_factory=list)
    tables: list[NormalizedTable] = Field(default_factory=list)


class LLMDocumentView(BaseModel):
    docTypeHint: str = "general_document"
    title: str | None = None
    texts: list[str] = Field(default_factory=list)
    tables: list[str] = Field(default_factory=list)
