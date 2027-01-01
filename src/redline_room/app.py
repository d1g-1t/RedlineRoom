"""FastAPI application factory and lifespan."""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from redline_room.api.errors import AppError, app_error_handler, http_exception_handler
from redline_room.api.routers import health
from redline_room.config import Settings, get_settings
from redline_room.logging_setup import setup_logging
from redline_room.otel_setup import setup_otel

log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    setup_logging(json_logs=True)
    setup_otel(service_name=settings.otel_service_name, exporter=settings.otel_exporter)

    # Deferred imports so smoke tests without DB still load the module
    from redline_room.db.engine import create_engine, create_session_factory
    from redline_room.jobs.runner import JobRunner
    from redline_room.sync.hub import RoomHub
    from redline_room.sync.notify import NotifyListener

    engine = create_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    hub = RoomHub(settings=settings, session_factory=session_factory)
    listener = NotifyListener(settings=settings, hub=hub, dsn=_asyncpg_dsn(settings.database_url))
    jobs = JobRunner(settings=settings, session_factory=session_factory, hub=hub)

    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.hub = hub
    app.state.notify_listener = listener
    app.state.jobs = jobs
    app.state.relax_readyz = False

    await listener.start()
    await jobs.start()
    log.info("app.started", instance_id=settings.instance_id)
    try:
        yield
    finally:
        log.info("app.stopping", instance_id=settings.instance_id)
        with contextlib.suppress(Exception):
            await hub.shutdown()
        with contextlib.suppress(Exception):
            await jobs.stop()
        with contextlib.suppress(Exception):
            await listener.stop()
        await engine.dispose()
        log.info("app.stopped", instance_id=settings.instance_id)


def _asyncpg_dsn(url: str) -> str:
    return url.replace("postgresql+asyncpg://", "postgresql://")


def create_app(settings: Settings | None = None, *, include_lifespan: bool = True) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="RedlineRoom",
        version="0.1.0",
        lifespan=lifespan if include_lifespan else None,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next: Any) -> Any:
        rid = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["x-request-id"] = rid
        return response

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)

    app.include_router(health.router)

    # Routers registered lazily so partial installs still import
    _register_routers(app, settings)

    with contextlib.suppress(Exception):
        app.mount("/demo", StaticFiles(directory="static/demo", html=True), name="demo")

    return app


def _register_routers(app: FastAPI, settings: Settings) -> None:
    from redline_room.api.routers import (
        approvals,
        comments,
        document,
        events,
        export,
        import_,
        invitations,
        members,
        rooms,
        suggestions,
        tickets,
        versions,
    )
    from redline_room.api.ws import events as ws_events
    from redline_room.api.ws import sync as ws_sync

    prefix = "/api/v1"
    app.include_router(rooms.router, prefix=prefix)
    app.include_router(members.router, prefix=prefix)
    app.include_router(invitations.router, prefix=prefix)
    app.include_router(tickets.router, prefix=prefix)
    app.include_router(suggestions.router, prefix=prefix)
    app.include_router(versions.router, prefix=prefix)
    app.include_router(approvals.router, prefix=prefix)
    app.include_router(document.router, prefix=prefix)
    app.include_router(comments.router, prefix=prefix)
    app.include_router(export.router, prefix=prefix)
    app.include_router(import_.router, prefix=prefix)
    app.include_router(events.router, prefix=prefix)
    app.include_router(ws_sync.router)
    app.include_router(ws_events.router)

    if settings.is_dev:
        from redline_room.api.routers import dev

        app.include_router(dev.router, prefix=prefix)
