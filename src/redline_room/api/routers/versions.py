"""Versions REST (FR-30–FR-35)."""
from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import AppError, not_found
from redline_room.api.schemas.common import VersionCreate
from redline_room.auth.deps import get_session, require_member
from redline_room.db.repositories import events as events_repo
from redline_room.db.repositories import versions as ver_repo
from redline_room.doc.views import accepted_view, content_sha256
from redline_room.sync.member_context import MemberContext
from redline_room.versions import service as ver_svc
from pycrdt import Doc
import hashlib

router = APIRouter(tags=["versions"])

@router.post("/rooms/{room_id}/versions", status_code=201)
async def create_version(room_id: UUID, body: VersionCreate, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    if ctx.role not in ("owner", "editor"):
        raise not_found()
    room = await request.app.state.hub.get_or_load(room_id)
    v = await ver_svc.create_version(
        session, room_id=room_id, doc=room.doc, label=body.label, note=body.note, created_by=UUID(ctx.user_id)
    )
    await events_repo.append_event(session, room_id=room_id, type="version_created", data={"number": v.number})
    return ver_svc.version_out(v)

@router.get("/rooms/{room_id}/versions")
async def list_versions(room_id: UUID, session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    vs = await ver_repo.list_versions(session, room_id)
    return [ver_svc.version_out(v) for v in vs]


@router.get("/rooms/{room_id}/versions/compare")
async def compare(
    room_id: UUID,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
    from_: int = Query(alias="from"),
    to: str = Query(...),
):
    # Registered before /versions/{n} so "compare" is not parsed as an int.
    vf = await ver_repo.get_version(session, room_id, from_)
    if vf is None:
        raise not_found()
    from redline_room.doc.types import ClauseView

    from_data = ver_svc.view_from_canonical(vf.accepted_canonical)
    from_view = [ClauseView(id=c["id"], number=c["number"], heading=c["heading"], body=c["body"]) for c in from_data]
    if to == "current":
        room = await request.app.state.hub.get_or_load(room_id)
        to_view = accepted_view(room.doc)
    else:
        vt = await ver_repo.get_version(session, room_id, int(to))
        if vt is None:
            raise not_found()
        to_data = ver_svc.view_from_canonical(vt.accepted_canonical)
        to_view = [ClauseView(id=c["id"], number=c["number"], heading=c["heading"], body=c["body"]) for c in to_data]
    return ver_svc.compare_views(from_view, to_view)


@router.get("/rooms/{room_id}/versions/{n}")
async def get_version(room_id: UUID, n: int, session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    v = await ver_repo.get_version(session, room_id, n)
    if v is None:
        raise not_found()
    if hashlib.sha256(v.accepted_canonical).hexdigest() != v.content_sha256:
        await events_repo.append_event(session, room_id=room_id, type="version_integrity_error", data={"number": n})
        raise AppError(status=500, code="version_integrity_error", title="Integrity Error", detail="Version hash mismatch")
    out = ver_svc.version_out(v)
    out["accepted_view"] = ver_svc.view_from_canonical(v.accepted_canonical)
    return out


@router.get("/rooms/{room_id}/versions/{n}/document")
async def get_version_document(room_id: UUID, n: int, session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    v = await ver_repo.get_version(session, room_id, n)
    if v is None:
        raise not_found()
    doc = Doc()
    doc.apply_update(v.snapshot)
    if content_sha256(accepted_view(doc)) != v.content_sha256:
        if hashlib.sha256(v.accepted_canonical).hexdigest() != v.content_sha256:
            raise AppError(status=500, code="version_integrity_error", title="Integrity Error", detail="hash mismatch")
    clauses = accepted_view(doc)
    return {"clauses": [{"id": c.id, "number": c.number, "heading": c.heading, "body": c.body} for c in clauses]}
