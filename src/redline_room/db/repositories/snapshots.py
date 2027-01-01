"""room_snapshots repository."""
from __future__ import annotations
import hashlib
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.models import RoomSnapshot

async def latest(session: AsyncSession, room_id: uuid.UUID) -> RoomSnapshot | None:
    q = await session.execute(
        select(RoomSnapshot).where(RoomSnapshot.room_id == room_id).order_by(RoomSnapshot.last_seq.desc()).limit(1)
    )
    return q.scalar_one_or_none()

async def save(session: AsyncSession, *, room_id: uuid.UUID, last_seq: int, state: bytes) -> RoomSnapshot:
    snap = RoomSnapshot(
        room_id=room_id, last_seq=last_seq, state=state, state_sha256=hashlib.sha256(state).hexdigest()
    )
    session.add(snap)
    await session.flush()
    return snap
