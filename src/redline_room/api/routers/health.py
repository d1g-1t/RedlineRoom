"""Health and readiness probes (FR-43)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(request: Request) -> Response:
    state = request.app.state
    db_ok = False
    listen_ok = False
    migrations = "unknown"
    try:
        engine = getattr(state, "engine", None)
        if engine is not None:
            from sqlalchemy import text

            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                row = await conn.execute(
                    text("SELECT version_num FROM alembic_version LIMIT 1")
                )
                ver = row.scalar_one_or_none()
                migrations = "head" if ver else "none"
            db_ok = True
    except Exception:  # noqa: BLE001
        db_ok = False
        migrations = "error"

    listener = getattr(state, "notify_listener", None)
    listen_ok = bool(listener and getattr(listener, "alive", False))

    body: dict[str, Any] = {
        "db": "ok" if db_ok else "fail",
        "listen": "ok" if listen_ok else "fail",
        "migrations": migrations,
    }
    status = 200 if db_ok and listen_ok and migrations == "head" else 503
    # During early boot / single-instance tests without LISTEN, allow db-only ready
    if getattr(state, "relax_readyz", False) and db_ok:
        status = 200
        if not listen_ok:
            body["listen"] = "skipped"
    return JSONResponse(content=body, status_code=status)
