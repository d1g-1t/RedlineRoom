"""versions / approvals repository."""
from __future__ import annotations
import uuid
from datetime import UTC, datetime
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from redline_room.db.models import Approval, Version

async def next_number(session: AsyncSession, room_id: uuid.UUID) -> int:
    q = await session.execute(select(func.coalesce(func.max(Version.number), 0)).where(Version.room_id == room_id))
    return int(q.scalar_one()) + 1

async def create_version(session: AsyncSession, **kwargs) -> Version:
    v = Version(**kwargs)
    session.add(v)
    await session.flush()
    return v

async def get_version(session: AsyncSession, room_id: uuid.UUID, number: int) -> Version | None:
    q = await session.execute(
        select(Version).where(Version.room_id == room_id, Version.number == number).options(selectinload(Version.approvals))
    )
    return q.scalar_one_or_none()

async def list_versions(session: AsyncSession, room_id: uuid.UUID) -> list[Version]:
    q = await session.execute(
        select(Version).where(Version.room_id == room_id).options(selectinload(Version.approvals)).order_by(Version.number)
    )
    return list(q.scalars().all())

async def add_approval(session: AsyncSession, *, version_id: uuid.UUID, party_id: uuid.UUID, member_id: uuid.UUID, content_sha256: str) -> Approval:
    a = Approval(version_id=version_id, party_id=party_id, member_id=member_id, content_sha256=content_sha256)
    session.add(a)
    await session.flush()
    return a

async def revoke_approval(session: AsyncSession, approval: Approval) -> None:
    approval.revoked_at = datetime.now(UTC)
    await session.flush()
