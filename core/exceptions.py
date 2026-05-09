"""Application exception hierarchy."""

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse


async def app_exception_handler(_request: Request, exc: "AppException") -> JSONResponse:
    """Global handler that converts AppException subclasses into JSON responses."""
    return JSONResponse(status_code=exc.status_code, content=exc.detail)


class AppException(HTTPException):
    """Base exception for all application-level errors."""

    def __init__(self, status_code: int, code: str, detail: str) -> None:
        self.code = code
        super().__init__(
            status_code=status_code,
            detail={"code": code, "message": detail},
        )


class NotFoundError(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, resource: str, identifier: str = "") -> None:
        detail = f"{resource} not found" + (f": {identifier}" if identifier else "")
        super().__init__(status_code=404, code="NOT_FOUND", detail=detail)


class ConflictError(AppException):
    """Raised when a request conflicts with the current state of a resource."""

    def __init__(self, detail: str) -> None:
        super().__init__(status_code=409, code="CONFLICT", detail=detail)


class ValidationError(AppException):
    """Raised when request data fails validation rules."""

    def __init__(self, detail: str) -> None:
        super().__init__(status_code=422, code="VALIDATION_ERROR", detail=detail)


class AuthenticationError(AppException):
    """Raised when credentials are missing or invalid."""

    def __init__(self, detail: str = "Could not validate credentials") -> None:
        super().__init__(status_code=401, code="AUTHENTICATION_ERROR", detail=detail)


class AuthorizationError(AppException):
    """Raised when the authenticated user lacks the required permissions."""

    def __init__(self, detail: str = "Insufficient permissions") -> None:
        super().__init__(status_code=403, code="AUTHORIZATION_ERROR", detail=detail)


class InfrastructureError(AppException):
    """Raised when an external service or infrastructure component fails."""

    def __init__(self, service: str, detail: str) -> None:
        super().__init__(
            status_code=500,
            code="INFRASTRUCTURE_ERROR",
            detail=f"{service} error: {detail}",
        )
