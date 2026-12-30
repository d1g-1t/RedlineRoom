"""Invitations (FR-2)."""
from __future__ import annotations
from typing import Annotated, Any
from uuid import UUID
from datetime import UTC, datetime
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import gone, not_found
from redline_room.api.schemas.common import InvitationCreate
from redline_room.auth.deps import current_user, get_session, require_member
from redline_room.db.repositories import members as members_repo
from redline_room.db.repositories import tickets as tickets_repo
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["invitations"])

@router.post("/rooms/{room_id}/invitations", status_code=201)
async def create_invitation(
    room_id: UUID, body: InvitationCreate, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> dict:
    if ctx.role != "owner":
        raise not_found()
    party = await members_repo.get_party_by_code(session, room_id, body.party_code)
    if party is None:
        raise not_found()
    inv, token = await tickets_repo.create_invitation(
        session, room_id=room_id, party_id=party.id, role=body.role,
        can_approve=body.can_approve, expires_in=body.expires_in,
    )
    base = request.app.state.settings.origins_list[0] if request.app.state.settings.origins_list else "http://localhost:8188"
    return {"token": token, "url": f"{base}/invite/{token}", "expires_at": inv.expires_at}

@router.post("/invitations/{token}/accept")
async def accept_invitation(
    token: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[dict[str, Any], Depends(current_user)],
) -> dict:
    inv = await tickets_repo.get_invitation_by_token(session, token)
    if inv is None:
        raise not_found()
    if inv.accepted_at is not None:
        raise gone("Invitation already accepted")
    if inv.expires_at < datetime.now(UTC):
        raise gone("Invitation expired")
    existing = await members_repo.get_active_membership(session, inv.room_id, user["id"])
    if existing:
        raise gone("Already a member")
    m = await members_repo.add_membership(
        session, room_id=inv.room_id, user_id=user["id"], party_id=inv.party_id,
        role=inv.role, can_approve=inv.can_approve,
    )
    inv.accepted_at = datetime.now(UTC)
    inv.accepted_by = user["id"]
    await session.flush()
    from sqlalchemy import select
    from redline_room.db.models import Party
    party = (await session.execute(select(Party).where(Party.id == m.party_id))).scalar_one()
    return {"id": m.id, "user_id": m.user_id, "party": party.code, "role": m.role, "can_approve": m.can_approve}
