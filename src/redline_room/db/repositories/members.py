"""Membership repository."""
from __future__ import annotations
import uuid
from datetime import UTC, datetime
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.models import Membership, Party, User

async def add_membership(
    session: AsyncSession, *, room_id: uuid.UUID, user_id: uuid.UUID, party_id: uuid.UUID, role: str, can_approve: bool = False
) -> Membership:
    m = Membership(room_id=room_id, user_id=user_id, party_id=party_id, role=role, can_approve=can_approve)
    session.add(m)
    await session.flush()
    return m

async def get_active_membership(session: AsyncSession, room_id: uuid.UUID, user_id: uuid.UUID) -> Membership | None:
    q = await session.execute(
        select(Membership).where(
            Membership.room_id == room_id, Membership.user_id == user_id, Membership.removed_at.is_(None)
        )
    )
    return q.scalar_one_or_none()

async def list_members(session: AsyncSession, room_id: uuid.UUID) -> list[Membership]:
    q = await session.execute(
        select(Membership).where(Membership.room_id == room_id, Membership.removed_at.is_(None))
    )
    return list(q.scalars().all())

async def count_owners(session: AsyncSession, room_id: uuid.UUID) -> int:
    q = await session.execute(
        select(func.count()).select_from(Membership).where(
            Membership.room_id == room_id, Membership.role == "owner", Membership.removed_at.is_(None)
        )
    )
    return int(q.scalar_one())

async def soft_remove(session: AsyncSession, membership: Membership) -> None:
    membership.removed_at = datetime.now(UTC)
    await session.flush()

async def get_party_by_code(session: AsyncSession, room_id: uuid.UUID, code: str) -> Party | None:
    q = await session.execute(select(Party).where(Party.room_id == room_id, Party.code == code))
    return q.scalar_one_or_none()

async def get_user(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    q = await session.execute(select(User).where(User.id == user_id))
    return q.scalar_one_or_none()

async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    q = await session.execute(select(User).where(func.lower(User.email) == email.lower()))
    return q.scalar_one_or_none()

async def create_user(session: AsyncSession, *, email: str, display_name: str) -> User:
    u = User(email=email, display_name=display_name)
    session.add(u)
    await session.flush()
    return u
