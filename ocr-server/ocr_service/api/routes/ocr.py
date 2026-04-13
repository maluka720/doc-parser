from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, UploadFile

from ...config import get_settings
from ...dependencies import get_document_parser_service
from ...schemas.request import ParseOptions
from ...schemas.response import ParseDocumentResponse
from ...services.document_parser import DocumentParserService

router = APIRouter(prefix='/documents', tags=['ocr'])


@router.post(
    '/parse',
    response_model=ParseDocumentResponse,
    summary='Parse a PDF or image document with PaddleOCR',
)
async def parse_document(
    file: UploadFile = File(..., description='PDF or image file.'),
    file_type: int | None = Form(default=None, alias='fileType'),
    use_doc_orientation_classify: bool = Form(default=False, alias='useDocOrientationClassify'),
    use_doc_unwarping: bool = Form(default=False, alias='useDocUnwarping'),
    use_chart_recognition: bool = Form(default=False, alias='useChartRecognition'),
    persist_assets: bool | None = Form(default=None, alias='persistAssets'),
    include_raw_result: bool = Form(default=False, alias='includeRawResult'),
    extract_fields: bool | None = Form(default=None, alias='extractFields'),
    llm_preset: str | None = Form(default=None, alias='llmPreset'),
    include_raw_model_text: bool | None = Form(default=None, alias='includeRawModelText'),
    service: DocumentParserService = Depends(get_document_parser_service),
) -> ParseDocumentResponse:
    settings = get_settings()
    options = ParseOptions(
        file_type=file_type,
        use_doc_orientation_classify=use_doc_orientation_classify,
        use_doc_unwarping=use_doc_unwarping,
        use_chart_recognition=use_chart_recognition,
        persist_assets=settings.persist_assets_by_default if persist_assets is None else persist_assets,
        include_raw_result=include_raw_result,
        extract_fields=settings.extract_fields_by_default if extract_fields is None else extract_fields,
        llm_preset=llm_preset,
        include_raw_model_text=settings.include_raw_model_text_by_default if include_raw_model_text is None else include_raw_model_text,
    )
    return await service.parse_document(file=file, options=options)
