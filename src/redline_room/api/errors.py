"""RFC 9457 problem+json error responses."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    def __init__(
        self,
        *,
        status: int,
        code: str,
        title: str,
        detail: str,
        type_uri: str = "about:blank",
        extra: dict[str, Any] | None = None,
    ) -> None:
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.type_uri = type_uri
        self.extra = extra or {}
        super().__init__(detail)


def problem_body(
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    request_id: str,
    type_uri: str = "about:blank",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": type_uri,
        "title": title,
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": request_id,
    }
    if extra:
        body.update(extra)
    return body


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or str(uuid4())
    return JSONResponse(
        status_code=exc.status,
        content=problem_body(
            status=exc.status,
            code=exc.code,
            title=exc.title,
            detail=exc.detail,
            request_id=request_id,
            type_uri=exc.type_uri,
            extra=exc.extra,
        ),
        media_type="application/problem+json",
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or str(uuid4())
    detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    code = "http_error"
    if isinstance(exc.detail, dict):
        code = str(exc.detail.get("code", code))
        detail = str(exc.detail.get("detail", detail))
    return JSONResponse(
        status_code=exc.status_code,
        content=problem_body(
            status=exc.status_code,
            code=code,
            title="HTTP Error",
            detail=detail,
            request_id=request_id,
        ),
        media_type="application/problem+json",
    )


def not_found(detail: str = "Not found") -> AppError:
    return AppError(status=404, code="not_found", title="Not Found", detail=detail)


def conflict(code: str, detail: str) -> AppError:
    return AppError(status=409, code=code, title="Conflict", detail=detail)


def forbidden(code: str, detail: str) -> AppError:
    return AppError(status=403, code=code, title="Forbidden", detail=detail)


def unauthorized(detail: str = "Unauthorized") -> AppError:
    return AppError(status=401, code="unauthorized", title="Unauthorized", detail=detail)


def gone(detail: str = "Gone") -> AppError:
    return AppError(status=410, code="gone", title="Gone", detail=detail)


def payload_too_large(detail: str = "Payload too large") -> AppError:
    return AppError(status=413, code="payload_too_large", title="Payload Too Large", detail=detail)
