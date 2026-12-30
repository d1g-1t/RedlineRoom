"""Comments REST (FR-37–FR-40)."""
from __future__ import annotations
from typing import Annotated
from uuid import UUID
from datetime import UTC, datetime
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import forbidden, not_found
from redline_room.api.schemas.common import CommentCreate
from redline_room.auth.deps import get_session, require_member
from redline_room.comments import service as comments_svc
from redline_room.db.models import Party
from redline_room.db.repositories import comments as comments_repo
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["comments"])

@router.get("/rooms/{room_id}/comments")
async def list_comments(room_id: UUID, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    room = await request.app.state.hub.get_or_load(room_id)
    rows = await comments_repo.list_visible(session, room_id, party.id)
    party_codes = {p.id: p.code for p in (await session.execute(select(Party).where(Party.room_id == room_id))).scalars()}
    return [comments_svc.to_out(c, room.doc, party_codes.get(c.party_id, "")) for c in rows]

@router.post("/rooms/{room_id}/comments", status_code=201)
async def create_comment(room_id: UUID, body: CommentCreate, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    settings = request.app.state.settings
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    room = await request.app.state.hub.get_or_load(room_id)
    c = await comments_svc.create(
        session, room_id=room_id, doc=room.doc, member=ctx, party_id=party.id,
        clause_id=body.clause_id, start=body.start, end=body.end, body=body.body,
        visibility=body.visibility, thread_id=body.thread_id, field=body.field,
        body_max=settings.comment_body_max, quote_max=settings.comment_quote_max,
    )
    out = comments_svc.to_out(c, room.doc, ctx.party)
    await room.broadcast_event({
        "type": "comment_created", "room_id": str(room_id),
        "at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "data": {**{k: str(v) if isinstance(v, UUID) else v for k, v in out.items()}, "visibility": c.visibility, "party": ctx.party},
    }, party_filter=ctx.party if c.visibility == "internal" else None)
    return out

@router.get("/rooms/{room_id}/comments/{cid}")
async def get_comment(room_id: UUID, cid: UUID, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    c = await comments_repo.get_comment(session, cid)
    if c is None or c.room_id != room_id or not comments_svc.can_see(c, party.id):
        raise not_found()
    room = await request.app.state.hub.get_or_load(room_id)
    return comments_svc.to_out(c, room.doc, ctx.party)

@router.delete("/rooms/{room_id}/comments/{cid}", status_code=204)
async def delete_comment(room_id: UUID, cid: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    c = await comments_repo.get_comment(session, cid)
    if c is None or c.room_id != room_id or not comments_svc.can_see(c, party.id):
        raise not_found()
    if str(c.author_id) != ctx.user_id and ctx.role != "owner":
        raise forbidden("role_forbidden", "only author or owner")
    await comments_repo.soft_delete(session, c)

@router.post("/rooms/{room_id}/comments/{cid}:resolve")
async def resolve_comment(room_id: UUID, cid: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    c = await comments_repo.get_comment(session, cid)
    if c is None or not comments_svc.can_see(c, party.id):
        raise not_found()
    if ctx.role not in comments_svc.COMMENT_ROLES:
        raise forbidden("role_forbidden", "cannot resolve")
    c.resolved_at = datetime.now(UTC)
    c.resolved_by = UUID(ctx.user_id)
    await session.flush()
    return {"id": c.id, "resolved_at": c.resolved_at}
