"""WS tickets (FR-21)."""
from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.schemas.common import TicketCreate
from redline_room.auth.deps import get_session, require_member
from redline_room.auth import tickets as tickets_svc
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["tickets"])

@router.post("/rooms/{room_id}/ws-tickets", status_code=201)
async def create_ticket(
    room_id: UUID, body: TicketCreate, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> dict:
    settings = request.app.state.settings
    token, expires = await tickets_svc.issue(
        session, user_id=UUID(ctx.user_id), room_id=room_id, purpose=body.purpose, ttl=settings.ws_ticket_ttl
    )
    path = f"/ws/rooms/{room_id}" if body.purpose == "sync" else f"/ws/rooms/{room_id}/events"
    return {"ticket": token, "expires_at": expires, "url": f"{path}?ticket=REDACTED"}
