import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import redact_secrets
from app.schemas.common import ApiError

logger = logging.getLogger(__name__)


class SentinelError(Exception):
    """Base domain exception mapped to standardized API error envelopes."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "INTERNAL_ERROR",
    ) -> None:
        self.message = redact_secrets(message)
        self.status_code = status_code
        self.error_code = error_code
        super().__init__(self.message)


class AuthenticationError(SentinelError):
    def __init__(
        self,
        message: str = "Authentication required or token invalid",
        error_code: str = "AUTH_TOKEN_INVALID",
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code=error_code,
        )


class AuthorizationError(SentinelError):
    def __init__(
        self,
        message: str = "You do not have permission to perform this action",
        error_code: str = "FORBIDDEN",
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code=error_code,
        )


class ResourceNotFoundError(SentinelError):
    def __init__(
        self,
        message: str = "Requested resource was not found",
        error_code: str = "NOT_FOUND",
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code=error_code,
        )


class RateLimitError(SentinelError):
    def __init__(
        self,
        message: str = "Rate limit exceeded. Please retry shortly.",
        error_code: str = "RATE_LIMITED",
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code=error_code,
        )


class AIKeyNotConfiguredError(SentinelError):
    def __init__(
        self,
        message: str = "No active Gemini API key is configured for your account",
        error_code: str = "AI_KEY_NOT_CONFIGURED",
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code=error_code,
        )


class AIProviderError(SentinelError):
    def __init__(
        self,
        message: str = "Unable to complete AI analysis",
        *,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        error_code: str = "AI_PROVIDER_ERROR",
    ) -> None:
        super().__init__(message, status_code=status_code, error_code=error_code)


class GitHubIntegrationError(SentinelError):
    def __init__(
        self,
        message: str = "GitHub integration request failed",
        *,
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        error_code: str = "GITHUB_API_ERROR",
    ) -> None:
        super().__init__(message, status_code=status_code, error_code=error_code)


class DatabaseError(SentinelError):
    def __init__(
        self,
        message: str = "A database error occurred while processing your request",
        error_code: str = "DATABASE_ERROR",
    ) -> None:
        super().__init__(
            message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code=error_code,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers enforcing standardized safe error payloads."""

    @app.exception_handler(SentinelError)
    async def handle_sentinel_error(_request: Request, exc: SentinelError) -> JSONResponse:
        payload = ApiError(message=exc.message, error_code=exc.error_code)
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        payload = ApiError(
            message="Request validation failed. Check required fields and formats.",
            error_code="VALIDATION_ERROR",
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=payload.model_dump(),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", redact_secrets(str(exc)))
        payload = ApiError(
            message="An unexpected internal error occurred.",
            error_code="INTERNAL_ERROR",
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
        )
