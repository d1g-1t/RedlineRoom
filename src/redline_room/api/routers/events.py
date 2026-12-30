"""Room events journal (FR-42)."""
from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import not_found
from redline_room.auth.deps import get_session, require_member
from redline_room.db.repositories import events as events_repo
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["events"])

@router.get("/rooms/{room_id}/events")
async def list_events(room_id: UUID, session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    if ctx.role != "owner":
        raise not_found()
    rows = await events_repo.list_events(session, room_id)
    return [{"id": e.id, "type": e.type, "data": e.data, "created_at": e.created_at, "actor_member_id": e.actor_member_id} for e in rows]
