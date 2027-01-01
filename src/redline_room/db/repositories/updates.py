"""room_updates repository."""
from __future__ import annotations
import uuid
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.models import RoomUpdate

async def append_update(
    session: AsyncSession, *, room_id: uuid.UUID, update: bytes, member_id: uuid.UUID | None, origin_instance: str
) -> RoomUpdate:
    row = RoomUpdate(room_id=room_id, update=update, member_id=member_id, origin_instance=origin_instance)
    session.add(row)
    await session.flush()
    return row

async def list_after(session: AsyncSession, room_id: uuid.UUID, after_seq: int) -> list[RoomUpdate]:
    q = await session.execute(
        select(RoomUpdate).where(RoomUpdate.room_id == room_id, RoomUpdate.seq > after_seq).order_by(RoomUpdate.seq)
    )
    return list(q.scalars().all())

async def notify(session: AsyncSession, payload: str) -> None:
    await session.execute(text("SELECT pg_notify('redline_room', :p)"), {"p": payload})
