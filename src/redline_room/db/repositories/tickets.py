"""ws_tickets / invitations repository."""
from __future__ import annotations
import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.db.models import Invitation, WsTicket

def sha256_hex(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

async def issue_ticket(
    session: AsyncSession, *, user_id: uuid.UUID, room_id: uuid.UUID, purpose: str, ttl: int
) -> tuple[str, datetime]:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(seconds=ttl)
    session.add(WsTicket(token_sha256=sha256_hex(token), user_id=user_id, room_id=room_id, purpose=purpose, expires_at=expires))
    await session.flush()
    return token, expires

async def consume_ticket(session: AsyncSession, token: str) -> WsTicket | None:
    h = sha256_hex(token)
    q = await session.execute(
        delete(WsTicket).where(WsTicket.token_sha256 == h, WsTicket.expires_at > datetime.now(UTC)).returning(WsTicket)
    )
    return q.scalar_one_or_none()

async def create_invitation(
    session: AsyncSession, *, room_id: uuid.UUID, party_id: uuid.UUID, role: str, can_approve: bool, expires_in: int
) -> tuple[Invitation, str]:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(seconds=expires_in)
    inv = Invitation(
        room_id=room_id, party_id=party_id, role=role, can_approve=can_approve,
        token_sha256=sha256_hex(token), expires_at=expires,
    )
    session.add(inv)
    await session.flush()
    return inv, token

async def get_invitation_by_token(session: AsyncSession, token: str) -> Invitation | None:
    q = await session.execute(select(Invitation).where(Invitation.token_sha256 == sha256_hex(token)))
    return q.scalar_one_or_none()
