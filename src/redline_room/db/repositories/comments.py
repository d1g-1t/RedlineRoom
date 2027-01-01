"""comments repository."""
from __future__ import annotations
import uuid
from datetime import UTC, datetime
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.models import Comment

async def create_comment(session: AsyncSession, **kwargs) -> Comment:
    c = Comment(**kwargs)
    session.add(c)
    await session.flush()
    return c

async def get_comment(session: AsyncSession, comment_id: uuid.UUID) -> Comment | None:
    q = await session.execute(select(Comment).where(Comment.id == comment_id, Comment.deleted_at.is_(None)))
    return q.scalar_one_or_none()

async def list_visible(session: AsyncSession, room_id: uuid.UUID, party_id: uuid.UUID) -> list[Comment]:
    q = await session.execute(
        select(Comment).where(
            Comment.room_id == room_id,
            Comment.deleted_at.is_(None),
            or_(Comment.visibility == "shared", Comment.party_id == party_id),
        ).order_by(Comment.created_at)
    )
    return list(q.scalars().all())

async def soft_delete(session: AsyncSession, comment: Comment) -> None:
    comment.deleted_at = datetime.now(UTC)
    await session.flush()
