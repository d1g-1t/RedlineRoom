"""WS ticket issue/consume wrappers."""
from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.repositories import tickets as tickets_repo

async def issue(session: AsyncSession, *, user_id: uuid.UUID, room_id: uuid.UUID, purpose: str, ttl: int) -> tuple[str, datetime]:
    return await tickets_repo.issue_ticket(session, user_id=user_id, room_id=room_id, purpose=purpose, ttl=ttl)

async def consume(session: AsyncSession, token: str):
    return await tickets_repo.consume_ticket(session, token)
