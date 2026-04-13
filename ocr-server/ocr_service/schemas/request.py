from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class ParseOptions:
    file_type: int | None = None
    use_doc_orientation_classify: bool = False
    use_doc_unwarping: bool = False
    use_chart_recognition: bool = False
    persist_assets: bool = True
    include_raw_result: bool = False
    extract_fields: bool = True
    llm_preset: str | None = None
    include_raw_model_text: bool = False
