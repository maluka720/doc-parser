from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..schemas.document import DocumentSourceRef, NormalizedBlock, NormalizedDocument, NormalizedPage, NormalizedTable


@dataclass(slots=True)
class _BlockCandidate:
    id: str
    page_no: int
    block_type: str
    text: str | None
    html: str | None
    image_ref: str | None
    bbox: list[int]
    order: int | None
    score: float | None
    source: DocumentSourceRef


class OCRDocumentNormalizer:
    _NOISE_LABELS = {
        "header",
        "footer",
        "number",
        "footnote",
        "aside_text",
    }
    _TITLE_LABELS = {"doc_title", "title"}
    _TEXT_LABELS = {"text", "paragraph", "list", "reference"}
    _TABLE_LABELS = {"table"}
    _IMAGE_LABELS = {"image", "figure", "header_image", "footer_image"}

    def normalize(self, payload: dict[str, Any]) -> NormalizedDocument:
        raw_result = self._unwrap_payload(payload)
        pages_payload = raw_result.get("layoutParsingResults") or []
        data_info_pages = (raw_result.get("dataInfo") or {}).get("pages") or []

        normalized_pages: list[NormalizedPage] = []
        block_candidates: list[_BlockCandidate] = []

        for page_index, page_payload in enumerate(pages_payload):
            if not isinstance(page_payload, dict):
                continue

            pruned_result = page_payload.get("prunedResult") or {}
            page_no = page_index + 1
            page_width, page_height = self._resolve_page_size(pruned_result, data_info_pages, page_index)
            page_title = self._resolve_page_title(pruned_result, page_payload)

            normalized_pages.append(
                NormalizedPage(
                    pageNo=page_no,
                    width=page_width,
                    height=page_height,
                    title=page_title,
                    metadata={
                        "blockCount": len(pruned_result.get("parsing_res_list") or []),
                        "hasMarkdown": bool((page_payload.get("markdown") or {}).get("text")),
                    },
                )
            )

            block_candidates.extend(self._build_page_blocks(page_no=page_no, page_payload=page_payload))

        sorted_blocks = self._sort_blocks(block_candidates)
        normalized_blocks = [
            NormalizedBlock(
                id=block.id,
                pageNo=block.page_no,
                type=block.block_type,
                text=block.text,
                html=block.html,
                imageRef=block.image_ref,
                bbox=block.bbox,
                order=block.order if block.order is not None else self._fallback_order_from_bbox(block.bbox),
                score=block.score,
                source=block.source,
            )
            for block in sorted_blocks
        ]

        normalized_tables = [
            NormalizedTable(
                id=block.id,
                pageNo=block.pageNo,
                html=block.html or "",
                bbox=block.bbox,
                order=block.order,
                score=block.score,
                source=block.source,
            )
            for block in normalized_blocks
            if block.type == "table" and block.html
        ]

        title = next((page.title for page in normalized_pages if page.title), None)
        return NormalizedDocument(
            title=title,
            pages=normalized_pages,
            blocks=normalized_blocks,
            tables=normalized_tables,
        )

    def _unwrap_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        if isinstance(payload.get("rawResult"), dict):
            return payload["rawResult"]
        return payload

    def _build_page_blocks(self, *, page_no: int, page_payload: dict[str, Any]) -> list[_BlockCandidate]:
        pruned_result = page_payload.get("prunedResult") or {}
        parsing_blocks = pruned_result.get("parsing_res_list") or []
        layout_boxes = (pruned_result.get("layout_det_res") or {}).get("boxes") or []

        detection_index = {
            (str(box.get("label")), tuple(self._as_bbox(box.get("coordinate")))): box
            for box in layout_boxes
            if isinstance(box, dict)
        }
        parsing_index = {
            (str(block.get("block_label")), tuple(self._as_bbox(block.get("block_bbox"))))
            for block in parsing_blocks
            if isinstance(block, dict)
        }

        blocks: list[_BlockCandidate] = []
        for block in parsing_blocks:
            if not isinstance(block, dict):
                continue

            raw_label = str(block.get("block_label") or "other")
            bbox = self._as_bbox(block.get("block_bbox"))
            detection = detection_index.get((raw_label, tuple(bbox)), {})
            block_type = self._normalize_block_type(raw_label)
            if block_type in {"header", "footer"}:
                continue
            if raw_label in self._NOISE_LABELS:
                continue

            content = block.get("block_content")
            text = self._normalize_text_content(content) if block_type in {"title", "text"} else None
            html = self._normalize_html_content(content) if block_type == "table" else None
            image_ref = self._build_image_ref(page_no, block_type, bbox, block.get("block_id")) if block_type == "image" else None

            blocks.append(
                _BlockCandidate(
                    id=self._build_block_id(page_no, block.get("block_id"), len(blocks) + 1),
                    page_no=page_no,
                    block_type=block_type,
                    text=text,
                    html=html,
                    image_ref=image_ref,
                    bbox=bbox,
                    order=self._resolve_order(block.get("block_order"), detection.get("order"), bbox),
                    score=self._safe_float(detection.get("score")),
                    source=DocumentSourceRef(
                        rawBlockId=self._safe_str(block.get("block_id")),
                        rawBlockLabel=raw_label,
                        groupId=self._safe_int(block.get("group_id")),
                        polygonPoints=self._normalize_polygon_points(
                            block.get("block_polygon_points") or detection.get("polygon_points")
                        ),
                    ),
                )
            )

        for box in layout_boxes:
            if not isinstance(box, dict):
                continue
            raw_label = str(box.get("label") or "other")
            bbox = self._as_bbox(box.get("coordinate"))
            if (raw_label, tuple(bbox)) in parsing_index:
                continue

            block_type = self._normalize_block_type(raw_label)
            if block_type == "image":
                blocks.append(
                    _BlockCandidate(
                        id=self._build_block_id(page_no, None, len(blocks) + 1),
                        page_no=page_no,
                        block_type="image",
                        text=None,
                        html=None,
                        image_ref=self._build_image_ref(page_no, "image", bbox, None),
                        bbox=bbox,
                        order=self._resolve_order(None, box.get("order"), bbox),
                        score=self._safe_float(box.get("score")),
                        source=DocumentSourceRef(
                            rawBlockId=None,
                            rawBlockLabel=raw_label,
                            groupId=None,
                            polygonPoints=self._normalize_polygon_points(box.get("polygon_points")),
                        ),
                    )
                )

        return blocks

    def _resolve_page_size(
        self,
        pruned_result: dict[str, Any],
        data_info_pages: list[dict[str, Any]],
        page_index: int,
    ) -> tuple[int | None, int | None]:
        width = self._safe_int(pruned_result.get("width"))
        height = self._safe_int(pruned_result.get("height"))
        if width is not None and height is not None:
            return width, height

        fallback = data_info_pages[page_index] if page_index < len(data_info_pages) else {}
        return self._safe_int(fallback.get("width")), self._safe_int(fallback.get("height"))

    def _resolve_page_title(self, pruned_result: dict[str, Any], page_payload: dict[str, Any]) -> str | None:
        for block in pruned_result.get("parsing_res_list") or []:
            if not isinstance(block, dict):
                continue
            label = str(block.get("block_label") or "")
            if label in self._TITLE_LABELS:
                title = self._normalize_text_content(block.get("block_content"))
                if title:
                    return title

        markdown_text = str((page_payload.get("markdown") or {}).get("text") or "")
        import re
        match = re.search(r"(?m)^#\s+(.+?)\s*$", markdown_text)
        if match:
            return match.group(1).strip()
        return None

    def _sort_blocks(self, blocks: list[_BlockCandidate]) -> list[_BlockCandidate]:
        ordered = sorted(
            blocks,
            key=lambda block: (
                block.page_no,
                0 if block.order is not None else 1,
                block.order if block.order is not None else self._fallback_order_from_bbox(block.bbox),
                block.bbox[1] if len(block.bbox) >= 2 else 0,
                block.bbox[0] if len(block.bbox) >= 1 else 0,
            ),
        )

        for index, block in enumerate(ordered, start=1):
            if block.order is None:
                block.order = index
        return ordered

    def _normalize_block_type(self, raw_label: str) -> str:
        if raw_label in self._TITLE_LABELS:
            return "title"
        if raw_label in self._TEXT_LABELS:
            return "text"
        if raw_label in self._TABLE_LABELS:
            return "table"
        if raw_label in {"header", "header_image"}:
            return "header"
        if raw_label in {"footer", "footer_image"}:
            return "footer"
        if raw_label in self._IMAGE_LABELS:
            return "image"
        return "other"

    def _resolve_order(self, *values: Any) -> int | None:
        for value in values:
            resolved = self._safe_int(value)
            if resolved is not None:
                return resolved
        return None

    def _build_block_id(self, page_no: int, raw_block_id: Any, fallback_index: int) -> str:
        suffix = self._safe_str(raw_block_id) or str(fallback_index)
        return f"p{page_no}_b{suffix}"

    def _build_image_ref(self, page_no: int, block_type: str, bbox: list[int], raw_block_id: Any) -> str:
        suffix = self._safe_str(raw_block_id) or "_".join(str(value) for value in bbox[:4]) or "image"
        return f"page-{page_no}-{block_type}-{suffix}"

    def _normalize_text_content(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def _normalize_html_content(self, value: Any) -> str | None:
        if value is None:
            return None
        html = str(value).strip()
        return html or None

    def _normalize_polygon_points(self, points: Any) -> list[list[float]]:
        if not isinstance(points, list):
            return []
        normalized: list[list[float]] = []
        for point in points:
            if isinstance(point, (list, tuple)) and len(point) >= 2:
                x = self._safe_float(point[0])
                y = self._safe_float(point[1])
                if x is not None and y is not None:
                    normalized.append([x, y])
        return normalized

    def _as_bbox(self, value: Any) -> list[int]:
        if not isinstance(value, (list, tuple)):
            return []
        bbox: list[int] = []
        for item in list(value)[:4]:
            resolved = self._safe_int(item)
            if resolved is not None:
                bbox.append(resolved)
        return bbox

    def _fallback_order_from_bbox(self, bbox: list[int]) -> int:
        if len(bbox) < 2:
            return 0
        return bbox[1] * 100000 + bbox[0]

    def _safe_int(self, value: Any) -> int | None:
        try:
            if value is None:
                return None
            return int(value)
        except (TypeError, ValueError):
            return None

    def _safe_float(self, value: Any) -> float | None:
        try:
            if value is None:
                return None
            return float(value)
        except (TypeError, ValueError):
            return None

    def _safe_str(self, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None
