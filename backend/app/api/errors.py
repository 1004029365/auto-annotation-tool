"""将 HTTP、校验和未预期的异常转换为统一响应。"""

import logging
from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.schemas.api import ApiError, ErrorDetail

logger = logging.getLogger(__name__)


def error_response(
    status: int, code: str, message: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    body = ApiError(error=ErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        status = error.status_code
        code = HTTPStatus(status).name if status in HTTPStatus._value2member_map_ else "HTTP_ERROR"
        return error_response(status, code, str(error.detail), error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        fields = [".".join(map(str, item["loc"])) for item in error.errors()]
        return error_response(422, "VALIDATION_ERROR", f"Invalid request: {', '.join(fields)}")

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unexpected API error: %s %s", request.method, request.url.path)
        return error_response(500, "INTERNAL_SERVER_ERROR", "Internal server error")
