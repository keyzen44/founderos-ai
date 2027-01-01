"""Domain exceptions and the consistent API error envelope.

Every error response has the shape:
    {"error": {"code": "...", "message": "...", "details": [...]}}
"""

from typing import Any, Optional

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for expected, user-facing application errors."""

    code: str = "APP_ERROR"
    status_code: int = 400

    def __init__(
        self,
        message: str,
        details: Optional[list[dict[str, Any]]] = None,
        code: Optional[str] = None,
        status_code: Optional[int] = None,
    ):
        super().__init__(message)
        self.message = message
        self.details = details or []
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class BadRequestError(AppError):
    code = "BAD_REQUEST"
    status_code = 400


class ValidationError(AppError):
    code = "VALIDATION_ERROR"
    status_code = 422


class AuthenticationError(AppError):
    code = "NOT_AUTHENTICATED"
    status_code = 401


class PermissionDenied(AppError):
    code = "PERMISSION_DENIED"
    status_code = 403


class CsrfError(AppError):
    code = "CSRF_FAILED"
    status_code = 403


class NotFoundError(AppError):
    code = "NOT_FOUND"
    status_code = 404


class ConflictError(AppError):
    code = "CONFLICT"
    status_code = 409


class AccountLockedError(AppError):
    code = "ACCOUNT_LOCKED"
    status_code = 423


class RateLimitedError(AppError):
    code = "RATE_LIMITED"
    status_code = 429


class ServiceUnavailableError(AppError):
    code = "SERVICE_UNAVAILABLE"
    status_code = 503


def error_body(code: str, message: str, details: Optional[list[dict[str, Any]]] = None) -> dict:
    """Build the standard error envelope."""
    return {"error": {"code": code, "message": message, "details": details or []}}


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """Convert AppError instances into the standard envelope."""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.message, exc.details),
    )


_HTTP_CODES = {
    400: "BAD_REQUEST",
    401: "NOT_AUTHENTICATED",
    403: "PERMISSION_DENIED",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    502: "UPSTREAM_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Convert FastAPI HTTPExceptions into the standard envelope."""
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(_HTTP_CODES.get(exc.status_code, "HTTP_ERROR"), str(exc.detail)),
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Map Pydantic validation failures into the standard envelope."""
    details = []
    for err in exc.errors():
        loc = [str(part) for part in err.get("loc", []) if part not in ("body", "query", "path")]
        details.append({"field": ".".join(loc) or "request", "message": err.get("msg", "Invalid value")})
    return JSONResponse(
        status_code=422,
        content=error_body("VALIDATION_ERROR", "The request contains invalid data.", details),
    )
