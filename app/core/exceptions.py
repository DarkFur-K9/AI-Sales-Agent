from typing import Any, Dict, Optional
from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base application exception for Casagrand Sales Agent."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=404, details=details)


class ValidationError(AppError):
    def __init__(self, message: str = "Validation failed", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=422, details=details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Unauthorized", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=401, details=details)


class ExternalServiceError(AppError):
    def __init__(self, message: str = "External service unavailable", details: Optional[Dict[str, Any]] = None):
        super().__init__(message=message, status_code=502, details=details)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    """FastAPI error handler for custom AppError exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "type": exc.__class__.__name__,
                "message": exc.message,
                "details": exc.details,
            }
        },
    )


async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """FastAPI error handler for unhandled internal server exceptions."""
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "type": "InternalServerError",
                "message": "An unexpected error occurred. Please try again later.",
            }
        },
    )
