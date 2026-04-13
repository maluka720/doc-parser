from __future__ import annotations

from pathlib import Path
from time import perf_counter
from urllib.parse import urlparse

from fastapi import UploadFile

from ..clients import LLMExtractionClient, PaddleOCRClient
from ..config import Settings
from ..exceptions import AppError, ValidationError
from ..schemas.extraction import ExtractionResult
from ..schemas.request import ParseOptions
from ..schemas.response import AssetLink, ErrorResponse, ParseDocumentResponse, ParseMeta, ParsedPage
from ..transforms import DocumentTransformer
from ..utils.files import ensure_directory, generate_request_id, load_upload, safe_relative_path


class DocumentParserService:
    def __init__(self, settings: Settings, client: PaddleOCRClient, llm_client: LLMExtractionClient) -> None:
        self.settings = settings
        self.client = client
        self.llm_client = llm_client
        self.transformer = DocumentTransformer()

    async def parse_document(self, file: UploadFile, options: ParseOptions) -> ParseDocumentResponse:
        started_at = perf_counter()
        document = await load_upload(
            file=file,
            max_upload_size_bytes=self.settings.max_upload_size_bytes,
            explicit_file_type=options.file_type,
        )
        request_id = generate_request_id()

        upstream_result = await self.client.parse_document(document=document, options=options)
        pages_payload = upstream_result.get('layoutParsingResults', [])
        if not isinstance(pages_payload, list):
            raise ValidationError('PaddleOCR response has an invalid layoutParsingResults structure.', detail=upstream_result)

        request_directory: Path | None = None
        if options.persist_assets:
            request_directory = ensure_directory(self.settings.storage_dir / request_id)

        pages: list[ParsedPage] = []
        for page_index, page_payload in enumerate(pages_payload):
            if not isinstance(page_payload, dict):
                continue
            parsed_page = await self._build_page_result(page_index=page_index, page_payload=page_payload, request_directory=request_directory)
            pages.append(parsed_page)

        elapsed_ms = int((perf_counter() - started_at) * 1000)
        normalized_document, llm_view = self.transformer.transform(upstream_result)

        extraction_result: ExtractionResult | None = None
        extraction_error: ErrorResponse | None = None
        if options.extract_fields:
            try:
                extraction_payload = await self.llm_client.extract_document(
                    request_id=request_id,
                    filename=document.filename,
                    normalized_document=normalized_document.model_dump(mode='json'),
                    llm_view=llm_view.model_dump(mode='json'),
                    preset=options.llm_preset,
                    include_raw_model_text=options.include_raw_model_text,
                )
                extraction_result = ExtractionResult.model_validate(extraction_payload)
            except AppError as exc:
                extraction_error = ErrorResponse(errorCode=exc.error_code, message=exc.message, detail=exc.detail)
            except Exception as exc:  # noqa: BLE001
                extraction_error = ErrorResponse(errorCode='llm_extraction_error', message='Unexpected error during LLM extraction.', detail=str(exc))

        return ParseDocumentResponse(
            requestId=request_id,
            filename=document.filename,
            fileType=document.file_type,
            contentType=document.content_type,
            pages=pages,
            meta=ParseMeta(
                provider='paddleocr',
                elapsedMs=elapsed_ms,
                pageCount=len(pages),
                persistedAssets=options.persist_assets,
                storageDir=str(request_directory) if request_directory else None,
            ),
            normalizedDocument=normalized_document,
            llmView=llm_view,
            extractionResult=extraction_result,
            extractionError=extraction_error,
            rawResult=upstream_result if options.include_raw_result else None,
        )

    async def _build_page_result(self, *, page_index: int, page_payload: dict, request_directory: Path | None) -> ParsedPage:
        markdown = page_payload.get('markdown') or {}
        markdown_text = markdown.get('text') or ''
        markdown_images = markdown.get('images') or {}
        output_images = page_payload.get('outputImages') or {}

        page_directory: Path | None = None
        markdown_file_path: str | None = None
        markdown_file_url: str | None = None

        if request_directory is not None:
            page_directory = ensure_directory(request_directory / f'page-{page_index + 1:03d}')
            markdown_file = page_directory / 'content.md'
            markdown_file.write_text(markdown_text, encoding='utf-8')
            markdown_file_path = str(markdown_file)
            markdown_file_url = self._to_public_url(markdown_file.relative_to(self.settings.storage_dir))

        markdown_assets = await self._collect_markdown_assets(page_index=page_index, markdown_images=markdown_images, page_directory=page_directory)
        output_assets = await self._collect_output_assets(page_index=page_index, output_images=output_images, page_directory=page_directory)

        return ParsedPage(
            pageIndex=page_index,
            markdownText=markdown_text,
            markdownFilePath=markdown_file_path,
            markdownFileUrl=markdown_file_url,
            markdownImages=markdown_assets,
            outputImages=output_assets,
        )

    async def _collect_markdown_assets(self, *, page_index: int, markdown_images: dict, page_directory: Path | None) -> list[AssetLink]:
        assets: list[AssetLink] = []
        if not isinstance(markdown_images, dict):
            return assets

        for fallback_index, (raw_path, source_url) in enumerate(markdown_images.items(), start=1):
            name = str(raw_path)
            local_path = None
            public_url = None
            download_error = None

            if page_directory is not None and isinstance(source_url, str) and source_url:
                relative_asset_path = safe_relative_path(name, fallback_name=f'markdown-image-{page_index + 1}-{fallback_index}.bin')
                target_file = page_directory / 'markdown-images' / relative_asset_path
                try:
                    asset_bytes = await self.client.download_binary(source_url)
                    ensure_directory(target_file.parent)
                    target_file.write_bytes(asset_bytes)
                    local_path = str(target_file)
                    public_url = self._to_public_url(target_file.relative_to(self.settings.storage_dir))
                except Exception as exc:  # noqa: BLE001
                    download_error = str(exc)

            assets.append(AssetLink(name=name, sourceUrl=str(source_url), localPath=local_path, publicUrl=public_url, downloadError=download_error))
        return assets

    async def _collect_output_assets(self, *, page_index: int, output_images: dict, page_directory: Path | None) -> list[AssetLink]:
        assets: list[AssetLink] = []
        if not isinstance(output_images, dict):
            return assets

        for fallback_index, (name, source_url) in enumerate(output_images.items(), start=1):
            local_path = None
            public_url = None
            download_error = None

            if page_directory is not None and isinstance(source_url, str) and source_url:
                suffix = self._infer_suffix_from_url(source_url)
                safe_name = safe_relative_path(f'{name}{suffix}', fallback_name=f'output-image-{page_index + 1}-{fallback_index}{suffix}')
                target_file = page_directory / 'output-images' / safe_name
                try:
                    asset_bytes = await self.client.download_binary(source_url)
                    ensure_directory(target_file.parent)
                    target_file.write_bytes(asset_bytes)
                    local_path = str(target_file)
                    public_url = self._to_public_url(target_file.relative_to(self.settings.storage_dir))
                except Exception as exc:  # noqa: BLE001
                    download_error = str(exc)

            assets.append(AssetLink(name=str(name), sourceUrl=str(source_url), localPath=local_path, publicUrl=public_url, downloadError=download_error))
        return assets

    def _to_public_url(self, relative_path: Path) -> str:
        relative = relative_path.as_posix().lstrip('/')
        return f"{self.settings.static_mount_path.rstrip('/')}/{relative}"

    @staticmethod
    def _infer_suffix_from_url(url: str) -> str:
        suffix = Path(urlparse(url).path).suffix.lower()
        return suffix if suffix else '.bin'
