"""room_events repository."""
from __future__ import annotations
import uuid
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.models import RoomEvent

async def append_event(
    session: AsyncSession, *, room_id: uuid.UUID, type: str, actor_member_id: uuid.UUID | None = None, data: dict[str, Any] | None = None
) -> RoomEvent:
    e = RoomEvent(room_id=room_id, type=type, actor_member_id=actor_member_id, data=data or {})
    session.add(e)
    await session.flush()
    return e

async def list_events(session: AsyncSession, room_id: uuid.UUID, *, after: uuid.UUID | None = None, limit: int = 100) -> list[RoomEvent]:
    stmt = select(RoomEvent).where(RoomEvent.room_id == room_id).order_by(RoomEvent.created_at).limit(limit)
    q = await session.execute(stmt)
    return list(q.scalars().all())
