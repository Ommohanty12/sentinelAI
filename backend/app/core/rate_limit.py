import logging
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.exceptions import RateLimitError
from app.db.client import get_supabase_client
from app.schemas.common import ApiError

logger = logging.getLogger(__name__)


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Enforce strict request payload size limits before body buffering."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        default_limit_bytes: int = 1_048_576,
        scan_limit_bytes: int = 524_288,
        webhook_limit_bytes: int = 5_242_880,
    ) -> None:
        super().__init__(app)
        self._default_limit = default_limit_bytes
        self._scan_limit = scan_limit_bytes
        self._webhook_limit = webhook_limit_bytes

    def _limit_for_path(self, path: str) -> int:
        if path.startswith("/webhook/"):
            return self._webhook_limit
        if path == "/api/v1/scan":
            return self._scan_limit
        return self._default_limit

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        limit = self._limit_for_path(request.url.path)
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > limit:
                    payload = ApiError(
                        message="Request payload exceeds maximum allowed size.",
                        error_code="PAYLOAD_TOO_LARGE",
                    )
                    return JSONResponse(status_code=413, content=payload.model_dump())
            except ValueError:
                payload = ApiError(
                    message="Invalid Content-Length header.",
                    error_code="VALIDATION_ERROR",
                )
                return JSONResponse(status_code=400, content=payload.model_dump())

        return await call_next(request)


async def enforce_shared_rate_limit(
    *,
    bucket_key: str,
    limit: int,
    window_seconds: int,
) -> None:
    """Enforce shared multi-instance rate limit via PostgreSQL check_rate_limit RPC."""
    db = get_supabase_client()
    try:
        res = db.rpc(
            "check_rate_limit",
            {
                "p_bucket_key": bucket_key,
                "p_limit": limit,
                "p_window_seconds": window_seconds,
            },
        ).execute()
        allowed = bool(res.data)
    except Exception as exc:
        logger.warning("Rate limit RPC unavailable (%s); failing open", exc.__class__.__name__)
        return

    if not allowed:
        raise RateLimitError()
