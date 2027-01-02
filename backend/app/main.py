import asyncio
import contextlib
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.router import api_v1_router
from app.api.v1.settings_provider import router as settings_provider_router
from app.api.webhooks.github import router as github_webhook_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, request_id_ctx
from app.core.rate_limit import RequestSizeLimitMiddleware
from app.workers.scan_worker import DurableScanWorker


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage shared HTTP client, durable background worker, and lifecycle resources."""
    settings = get_settings()
    configure_logging(settings.LOG_LEVEL)
    http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(connect=5.0, read=15.0, write=15.0, pool=5.0)
    )
    app.state.http_client = http_client

    worker: DurableScanWorker | None = None
    worker_task: asyncio.Task[None] | None = None
    if settings.ENABLE_EMBEDDED_WORKER:
        worker = DurableScanWorker(http_client=http_client)
        app.state.scan_worker = worker
        worker_task = asyncio.create_task(worker.run_forever())
    else:
        app.state.scan_worker = None

    try:
        yield
    finally:
        if worker is not None and worker_task is not None:
            worker.stop()
            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.wait_for(worker_task, timeout=10.0)
        await http_client.aclose()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs" if settings.ENVIRONMENT == "development" else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    app.add_middleware(RequestSizeLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def attach_request_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(github_webhook_router)
    app.include_router(api_v1_router)
    app.include_router(settings_provider_router)
    return app


app = create_app()
