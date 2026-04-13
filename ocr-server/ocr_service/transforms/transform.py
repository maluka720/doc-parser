from __future__ import annotations

from ..schemas.document import LLMDocumentView, NormalizedBlock, NormalizedDocument


class DocumentViewTransformer:
    def transform(self, document: NormalizedDocument) -> tuple[NormalizedDocument, LLMDocumentView]:
        doc_type_hint = self._detect_doc_type_hint(title=document.title, blocks=document.blocks)
        transformed_document = document.model_copy(update={"docTypeHint": doc_type_hint})
        llm_view = self._build_llm_view(transformed_document)
        return transformed_document, llm_view

    def _build_llm_view(self, document: NormalizedDocument) -> LLMDocumentView:
        texts = [
            block.text.strip()
            for block in document.blocks
            if block.type in {"title", "text"} and block.text and block.text.strip()
        ]
        tables = [table.html for table in document.tables if table.html.strip()]
        return LLMDocumentView(
            docTypeHint=document.docTypeHint,
            title=document.title,
            texts=texts,
            tables=tables,
        )

    def _detect_doc_type_hint(self, *, title: str | None, blocks: list[NormalizedBlock]) -> str:
        sample_texts = [title or ""]
        sample_texts.extend(block.text or "" for block in blocks if block.type in {"title", "text"})
        joined = "\n".join(text for text in sample_texts if text).lower()

        if "模具规格书" in joined or "模具规格说明书" in joined:
            return "mold_specification"
        if "bom" in joined:
            return "bom"
        if "报价单" in joined or "quotation" in joined:
            return "quotation"
        return "general_document"
