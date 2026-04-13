from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .schemas.response import ErrorResponse


class AppError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        error_code: str,
        detail: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.detail = detail


class ConfigurationError(AppError):
    def __init__(self, message: str, detail: Any | None = None) -> None:
        super().__init__(
            message,
            status_code=500,
            error_code="configuration_error",
            detail=detail,
        )


class ValidationError(AppError):
    def __init__(self, message: str, detail: Any | None = None) -> None:
        super().__init__(
            message,
            status_code=400,
            error_code="validation_error",
            detail=detail,
        )


class UpstreamServiceError(AppError):
    def __init__(self, message: str, detail: Any | None = None) -> None:
        super().__init__(
            message,
            status_code=502,
            error_code="upstream_service_error",
            detail=detail,
        )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        payload = ErrorResponse(
            errorCode=exc.error_code,
            message=exc.message,
            detail=exc.detail,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        payload = ErrorResponse(
            errorCode="request_validation_error",
            message="Request validation failed.",
            detail=exc.errors(),
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        payload = ErrorResponse(
            errorCode="internal_server_error",
            message="Unexpected server error.",
            detail=str(exc),
        )
        return JSONResponse(status_code=500, content=payload.model_dump())
