"""Export DOCX (FR-41)."""
from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import conflict, not_found
from redline_room.auth.deps import get_session, require_member
from redline_room.db.models import Party
from redline_room.db.repositories import comments as comments_repo
from redline_room.db.repositories import versions as ver_repo
from redline_room.doc.views import content_sha256, accepted_view, list_suggestions
from redline_room.export.docx_export import export_docx
from redline_room.sync.member_context import MemberContext
from pycrdt import Doc

router = APIRouter(tags=["export"])

@router.get("/rooms/{room_id}/export.docx")
async def export_room(
    room_id: UUID, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
    version: str = Query("current"),
    mode: str = Query("clean"),
    allow_pending: bool = Query(False),
    include_internal: bool = Query(False),
    from_: int | None = Query(None, alias="from"),
):
    hub = request.app.state.hub
    if version == "current":
        room = await hub.get_or_load(room_id)
        doc = room.doc
        sha = content_sha256(accepted_view(doc))
        if mode == "clean" and list_suggestions(doc) and not allow_pending:
            raise conflict("has_pending_suggestions", "Pending suggestions present")
    else:
        v = await ver_repo.get_version(session, room_id, int(version))
        if v is None:
            raise not_found()
        doc = Doc()
        doc.apply_update(v.snapshot)
        sha = v.content_sha256
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    rows = await comments_repo.list_visible(session, room_id, party.id)
    comments = [{"body": c.body, "visibility": c.visibility, "party": ctx.party if c.party_id == party.id else "", "author": str(c.author_id)} for c in rows]
    data = export_docx(
        doc, mode=mode, comments=comments, include_internal=include_internal,
        caller_party=ctx.party, content_sha256=sha,
    )
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=export.docx"},
    )
