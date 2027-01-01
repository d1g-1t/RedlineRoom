"""Room repository."""
from __future__ import annotations
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from redline_room.db.models import Membership, Party, Room

async def create_room(session: AsyncSession, *, title: str, created_by: uuid.UUID) -> Room:
    room = Room(title=title, created_by=created_by)
    session.add(room)
    await session.flush()
    return room

async def get_room(session: AsyncSession, room_id: uuid.UUID) -> Room | None:
    q = await session.execute(
        select(Room).where(Room.id == room_id).options(selectinload(Room.parties), selectinload(Room.memberships))
    )
    return q.scalar_one_or_none()

async def list_user_rooms(session: AsyncSession, user_id: uuid.UUID) -> list[Room]:
    q = await session.execute(
        select(Room)
        .join(Membership, Membership.room_id == Room.id)
        .where(Membership.user_id == user_id, Membership.removed_at.is_(None))
        .options(selectinload(Room.parties))
    )
    return list(q.scalars().unique().all())

async def set_status(session: AsyncSession, room: Room, status: str) -> Room:
    room.status = status
    await session.flush()
    return room
