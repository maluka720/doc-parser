from __future__ import annotations

import base64
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from ..exceptions import ValidationError

PDF_FILE_TYPE = 0
IMAGE_FILE_TYPE = 1

PDF_EXTENSIONS = {".pdf"}
IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".webp",
    ".tif",
    ".tiff",
}
CONTENT_TYPE_MAPPING = {
    "application/pdf": PDF_FILE_TYPE,
    "image/png": IMAGE_FILE_TYPE,
    "image/jpeg": IMAGE_FILE_TYPE,
    "image/jpg": IMAGE_FILE_TYPE,
    "image/bmp": IMAGE_FILE_TYPE,
    "image/webp": IMAGE_FILE_TYPE,
    "image/tiff": IMAGE_FILE_TYPE,
}


@dataclass(slots=True)
class UploadedDocument:
    filename: str
    content_type: str | None
    file_type: int
    file_bytes: bytes


async def load_upload(
    *,
    file: UploadFile,
    max_upload_size_bytes: int,
    explicit_file_type: int | None = None,
) -> UploadedDocument:
    filename = sanitize_filename(file.filename)
    file_bytes = await file.read()
    if not file_bytes:
        raise ValidationError("Uploaded file is empty.")
    if len(file_bytes) > max_upload_size_bytes:
        raise ValidationError(
            "Uploaded file exceeds the configured size limit.",
            detail={
                "filename": filename,
                "sizeBytes": len(file_bytes),
                "maxSizeBytes": max_upload_size_bytes,
            },
        )

    content_type = file.content_type
    file_type = detect_file_type(
        filename=filename,
        content_type=content_type,
        explicit_file_type=explicit_file_type,
    )
    return UploadedDocument(
        filename=filename,
        content_type=content_type,
        file_type=file_type,
        file_bytes=file_bytes,
    )


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        return "upload.bin"
    return Path(filename).name


def detect_file_type(
    *,
    filename: str,
    content_type: str | None,
    explicit_file_type: int | None = None,
) -> int:
    if explicit_file_type is not None:
        if explicit_file_type not in {PDF_FILE_TYPE, IMAGE_FILE_TYPE}:
            raise ValidationError("fileType must be 0 for PDF or 1 for image.")
        return explicit_file_type

    suffix = Path(filename).suffix.lower()
    if suffix in PDF_EXTENSIONS:
        return PDF_FILE_TYPE
    if suffix in IMAGE_EXTENSIONS:
        return IMAGE_FILE_TYPE
    if content_type and content_type.lower() in CONTENT_TYPE_MAPPING:
        return CONTENT_TYPE_MAPPING[content_type.lower()]

    raise ValidationError(
        "Unsupported file type. Only PDF and common image formats are allowed.",
        detail={"filename": filename, "contentType": content_type},
    )


def to_base64(file_bytes: bytes) -> str:
    return base64.b64encode(file_bytes).decode("ascii")


def ensure_directory(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def generate_request_id() -> str:
    return uuid.uuid4().hex


def safe_relative_path(raw_path: str, *, fallback_name: str) -> Path:
    normalized = (raw_path or "").replace("\\", "/").strip("/")
    if not normalized:
        return Path(fallback_name)

    safe_parts = [
        part
        for part in Path(normalized).parts
        if part not in {"", ".", ".."}
    ]
    if not safe_parts:
        return Path(fallback_name)
    return Path(*safe_parts)
