"""Members REST (FR-3, FR-4)."""
from __future__ import annotations
from typing import Annotated, Any
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import conflict, not_found
from redline_room.api.schemas.common import MemberPatch
from redline_room.auth.deps import get_session, require_member
from redline_room.db.repositories import events as events_repo
from redline_room.db.repositories import members as members_repo
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["members"])

@router.get("/rooms/{room_id}/members")
async def list_members(
    room_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> list[dict]:
    members = await members_repo.list_members(session, room_id)
    out = []
    for m in members:
        user = await members_repo.get_user(session, m.user_id)
        from sqlalchemy import select
        from redline_room.db.models import Party
        party = (await session.execute(select(Party).where(Party.id == m.party_id))).scalar_one()
        out.append({
            "id": m.id, "user_id": m.user_id, "party": party.code, "role": m.role,
            "can_approve": m.can_approve, "display_name": user.display_name if user else None,
        })
    return out

@router.patch("/rooms/{room_id}/members/{mid}")
async def patch_member(
    room_id: UUID, mid: UUID, body: MemberPatch, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> dict:
    if ctx.role != "owner":
        raise not_found()
    members = await members_repo.list_members(session, room_id)
    target = next((m for m in members if m.id == mid), None)
    if target is None:
        raise not_found()
    if body.role is not None:
        if target.role == "owner" and body.role != "owner":
            if await members_repo.count_owners(session, room_id) <= 1:
                raise conflict("last_owner", "Cannot demote the last owner")
        if body.role == "viewer" and (body.can_approve if body.can_approve is not None else target.can_approve):
            raise conflict("invalid_role", "viewer cannot approve")
        target.role = body.role
    if body.can_approve is not None:
        target.can_approve = body.can_approve
    await session.flush()
    await events_repo.append_event(session, room_id=room_id, type="member_changed", data={"member_id": str(mid)})
    hub = request.app.state.hub
    await hub.close_member_connections(room_id, str(target.user_id), code=4409)
    return {"id": target.id, "role": target.role, "can_approve": target.can_approve}

@router.delete("/rooms/{room_id}/members/{mid}", status_code=204)
async def delete_member(
    room_id: UUID, mid: UUID, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> None:
    if ctx.role != "owner":
        raise not_found()
    members = await members_repo.list_members(session, room_id)
    target = next((m for m in members if m.id == mid), None)
    if target is None:
        raise not_found()
    if target.role == "owner" and await members_repo.count_owners(session, room_id) <= 1:
        raise conflict("last_owner", "Cannot remove the last owner")
    await members_repo.soft_remove(session, target)
    await events_repo.append_event(session, room_id=room_id, type="member_removed", data={"member_id": str(mid)})
    await request.app.state.hub.close_member_connections(room_id, str(target.user_id), code=4403)
