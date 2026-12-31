"""Suggestions accept/reject REST (FR-11)."""
from __future__ import annotations
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import conflict, not_found
from redline_room.api.schemas.common import BatchSuggestions
from redline_room.auth.deps import get_session, require_member
from redline_room.db.repositories import events as events_repo
from redline_room.doc.suggestions import resolve_batch, resolve_suggestion
from redline_room.sync.member_context import MemberContext
from pycrdt import create_update_message

router = APIRouter(tags=["suggestions"])

async def _resolve(room_id, sid, action, request, session, ctx):
    if ctx.role not in ("owner", "editor"):
        raise not_found()
    if ctx.room_status == "closed":
        raise conflict("room_closed", "Room is closed")
    hub = request.app.state.hub
    room = await hub.get_or_load(room_id)
    before = room.doc.get_update()
    ok = resolve_suggestion(room.doc, sid, action)
    if not ok:
        raise conflict("suggestion_not_found", "Suggestion not found")
    after = room.doc.get_update()
    # compute incremental update approx: full state as update for simplicity
    from pycrdt import Doc
    # Persist full delta: apply get_update of current as new update from empty+before is hard;
    # store full state update bytes by encoding difference via merge — use after as snapshot update
    # For CRDT, re-broadcasting full get_update works for clients that merge.
    update = after  # clients apply_update merges
    async def persist(upd, mem):
        return await hub.persist_and_notify(room, upd, mem)
    seq = await hub.persist_and_notify(room, update, ctx)
    room.last_seq = seq
    await room.broadcast_binary(create_update_message(update))
    await events_repo.append_event(session, room_id=room_id, type="suggestion_resolved",
                                   actor_member_id=UUID(ctx.member_id), data={"id": sid, "action": action})
    return {"resolved": [sid]}

@router.post("/rooms/{room_id}/suggestions/{sid}:accept")
async def accept_one(room_id: UUID, sid: str, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    return await _resolve(room_id, sid, "accept", request, session, ctx)

@router.post("/rooms/{room_id}/suggestions/{sid}:reject")
async def reject_one(room_id: UUID, sid: str, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    return await _resolve(room_id, sid, "reject", request, session, ctx)

@router.post("/rooms/{room_id}/suggestions:batch")
async def batch(room_id: UUID, body: BatchSuggestions, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    if ctx.role not in ("owner", "editor"):
        raise not_found()
    if body.action not in ("accept", "reject"):
        raise conflict("bad_action", "action must be accept|reject")
    hub = request.app.state.hub
    room = await hub.get_or_load(room_id)
    resolved = resolve_batch(room.doc, action=body.action, ids=body.ids, author=body.author, party=body.party)
    update = room.doc.get_update()
    seq = await hub.persist_and_notify(room, update, ctx)
    room.last_seq = seq
    await room.broadcast_binary(create_update_message(update))
    return {"resolved": resolved}
