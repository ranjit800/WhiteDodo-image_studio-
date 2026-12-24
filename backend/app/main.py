import asyncio
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from bson.errors import InvalidId
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.middleware import gzip as starlette_gzip
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request as StarletteRequest
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.cors import cors_headers_for_origin
from app.core.cors import cors_origins_from_settings as _cors_origins_from_settings
from app.core.cors import validate_production_cors as _validate_production_cors
from app.core.lockdown import LockdownMiddleware, load_lock_state
from app.db.indexes import ensure_task_grouping_indexes
from app.db.mongodb import mongodb_lifespan
from app.services.google_drive import DriveAccessError, DriveNotConfiguredError, DriveTransientError
from app.services.lot_setup import LotSetupUnavailableError
from app.services.openai_http import aclose_shared_openai_http_client
from app.services.storage import StorageUnavailableError
from app.worker import (
    install_blocking_io_pool,
    start_background_workers,
    stop_background_workers,
)

logger = logging.getLogger("sku_platform.errors")
_INVALID_ID_VALUE = re.compile(r"^'(?P<value>.*)' is not a valid ObjectId")


def invalid_id_status(path: str, exc: InvalidId) -> tuple[int, str]:
    """A malformed id in the URL names something that can't exist (404); one from a
    request body is the caller's mistake (400). Neither is a server error."""
    match = _INVALID_ID_VALUE.match(str(exc))
    value = match.group("value") if match else ""
    if value and value in path.split("/"):
        return 404, "Not found."
    return 400, f"Invalid id: {value}" if value else "Invalid id."

def _gzip_skips_event_streams() -> bool:
    """Older Starlette gzips (and so buffers) Server-Sent Event streams; only newer
    versions exclude them, so compression is enabled only there."""
    excluded = getattr(starlette_gzip, "DEFAULT_EXCLUDED_CONTENT_TYPES", ())
    return "text/event-stream" in excluded


MULTIPART_MAX_FILES = 6000
MULTIPART_MAX_FIELDS = 12000
MULTIPART_MAX_PART_SIZE = 1024 * 1024


def configure_multipart_limits() -> None:
    # Create Own folder uploads can legitimately exceed Starlette's 1000-file default.
    original_form = StarletteRequest.form
    original_get_form = StarletteRequest._get_form
    if getattr(original_form, "_sku_platform_patched", False):
        return

    def form(
        self: StarletteRequest,
        *,
        max_files: int | float = MULTIPART_MAX_FILES,
        max_fields: int | float = MULTIPART_MAX_FIELDS,
        max_part_size: int = MULTIPART_MAX_PART_SIZE,
    ):
        return original_form(
            self,
            max_files=max_files,
            max_fields=max_fields,
            max_part_size=max_part_size,
        )

    async def _get_form(
        self: StarletteRequest,
        *,
        max_files: int | float = MULTIPART_MAX_FILES,
        max_fields: int | float = MULTIPART_MAX_FIELDS,
        max_part_size: int = MULTIPART_MAX_PART_SIZE,
    ):
        return await original_get_form(
            self,
            max_files=max_files,
            max_fields=max_fields,
            max_part_size=max_part_size,
        )

    form._sku_platform_patched = True
    _get_form._sku_platform_patched = True
    StarletteRequest.form = form
    StarletteRequest._get_form = _get_form


class VaryOriginMiddleware:
    """Mark every response as varying by Origin.

    CORSMiddleware only adds CORS headers when a request carries an Origin, and an <img>
    request never does. Without `Vary: Origin` the browser caches that header-less image
    response and reuses it for a later cross-origin fetch of the same URL (a download, the
    image-format probe), which it then blocks for missing CORS headers. Pure ASGI, so
    streamed responses pass through untouched.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_vary(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                vary = headers.get("vary")
                tokens = {token.strip().lower() for token in (vary or "").split(",")}
                if "origin" not in tokens and "*" not in tokens:
                    headers["vary"] = f"{vary}, Origin" if vary else "Origin"
            await send(message)

        await self.app(scope, receive, send_with_vary)


async def _refresh_lock_state_loop(app: FastAPI) -> None:
    """Re-read the cached lockdown state so every worker process converges within a few
    seconds of a lock/unlock performed by any one of them."""
    while True:
        try:
            await asyncio.sleep(5)
            app.state.lock_state = await load_lock_state(app.state.mongodb)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Failed to refresh cached lock state")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    install_blocking_io_pool(settings)
    async with mongodb_lifespan(app, settings):
        await ensure_task_grouping_indexes(app.state.mongodb)
        app.state.lock_state = await load_lock_state(app.state.mongodb)
        # With EMBEDDED_WORKERS_ENABLED=false the background work runs in its own
        # `python -m app.worker` process, so this one only serves requests.
        background_tasks = (
            start_background_workers(app.state.mongodb, settings)
            if settings.embedded_workers_enabled
            else []
        )
        lock_refresh_task = asyncio.create_task(_refresh_lock_state_loop(app))
        try:
            yield
        finally:
            lock_refresh_task.cancel()
            await stop_background_workers([*background_tasks, lock_refresh_task])
            await aclose_shared_openai_http_client()


def create_app(settings: Settings | None = None) -> FastAPI:
    configure_multipart_limits()
    resolved_settings = settings or get_settings()
    app = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    # Browsers treat localhost and 127.0.0.1 as different origins even though they
    # resolve to the same machine - allow both variants locally so it doesn't matter
    # which one ends up in the address bar (production's FRONTEND_ORIGIN is some real
    # single domain, where neither substitution triggers).
    allow_origins = set(_cors_origins_from_settings(resolved_settings))
    _validate_production_cors(resolved_settings, allow_origins)
    logger.info("Credentialed CORS allowed origins: %s", ", ".join(sorted(allow_origins)))

    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(allow_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
    )
    app.add_middleware(VaryOriginMiddleware)
    if _gzip_skips_event_streams():
        # Large JSON (a Work Lot's grid data) is mostly repeated prompt text and shrinks
        # ~10x. Images, ZIPs and live event streams are excluded by Starlette itself.
        app.add_middleware(GZipMiddleware, minimum_size=1024)
    else:
        logger.warning("GZip disabled: this Starlette version would buffer event streams.")
    # Added last so it is the outermost user middleware: an emergency lockdown short-
    # circuits every non-allow-listed request with 503 before routing or auth runs.
    app.add_middleware(LockdownMiddleware, settings=resolved_settings)
    app.include_router(api_router, prefix=resolved_settings.api_prefix)

    def cors_headers(request: Request) -> dict[str, str]:
        return cors_headers_for_origin(resolved_settings, request.headers.get("origin"))

    def service_unavailable_response(request: Request, detail: str) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": detail},
            headers=cors_headers(request),
        )

    @app.exception_handler(DriveNotConfiguredError)
    async def handle_drive_not_configured(
        request: Request, exc: DriveNotConfiguredError
    ) -> JSONResponse:
        logger.error("Google Drive unavailable on %s %s: %s", request.method, request.url.path, exc)
        return service_unavailable_response(request, str(exc))

    @app.exception_handler(DriveTransientError)
    async def handle_drive_unavailable(request: Request, exc: DriveTransientError) -> JSONResponse:
        logger.error("Google Drive unavailable on %s %s: %s", request.method, request.url.path, exc)
        return service_unavailable_response(request, str(exc))

    @app.exception_handler(DriveAccessError)
    async def handle_drive_access_error(request: Request, exc: DriveAccessError) -> JSONResponse:
        logger.error("Google Drive rejected %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=409,
            content={"detail": str(exc)},
            headers=cors_headers(request),
        )

    @app.exception_handler(StorageUnavailableError)
    async def handle_storage_unavailable(
        request: Request, exc: StorageUnavailableError
    ) -> JSONResponse:
        logger.error(
            "Cloudflare R2 unavailable on %s %s: %s", request.method, request.url.path, exc
        )
        return service_unavailable_response(request, str(exc))

    @app.exception_handler(LotSetupUnavailableError)
    async def handle_lot_setup_unavailable(
        request: Request, exc: LotSetupUnavailableError
    ) -> JSONResponse:
        logger.error("Lot setup unavailable on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=409,
            content={"detail": "This lot's setup is unavailable. Ask the Team Leader to check it."},
            headers=cors_headers(request),
        )

    @app.exception_handler(InvalidId)
    async def handle_invalid_id(request: Request, exc: InvalidId) -> JSONResponse:
        status_code, detail = invalid_id_status(request.scope.get("path", ""), exc)
        return JSONResponse(
            status_code=status_code,
            content={"detail": detail},
            headers=cors_headers(request),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # A handler registered for the bare `Exception` class is installed onto
        # Starlette's ServerErrorMiddleware (not ExceptionMiddleware) - that's outside
        # CORSMiddleware in the stack, so CORSMiddleware never gets a chance to add its
        # headers to whatever this handler returns, registered or not. Without a CORS
        # header the browser blocks reading the response entirely and reports the whole
        # request as a generic "Failed to fetch" instead of showing the real error, so
        # the header has to be added by hand here, matching the same allow-list
        # CORSMiddleware itself uses above.
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
            headers=cors_headers(request),
        )

    return app


app = create_app()
