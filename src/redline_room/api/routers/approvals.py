"""Approvals REST (FR-31–FR-32)."""
from __future__ import annotations
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import not_found
from redline_room.api.schemas.common import ApprovalIn
from redline_room.auth.deps import get_session, require_member
from redline_room.db.models import Party
from redline_room.db.repositories import events as events_repo
from redline_room.db.repositories import versions as ver_repo
from redline_room.sync.member_context import MemberContext
from redline_room.versions import approvals as appr
from redline_room.versions import service as ver_svc

router = APIRouter(tags=["approvals"])

@router.post("/rooms/{room_id}/versions/{n}/approvals", status_code=201)
async def approve(room_id: UUID, n: int, body: ApprovalIn, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    if not ctx.can_approve:
        raise not_found()
    v = await ver_repo.get_version(session, room_id, n)
    if v is None:
        raise not_found()
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    a = await appr.approve(session, version=v, party_id=party.id, member_id=UUID(ctx.member_id), content_sha256_client=body.content_sha256)
    await events_repo.append_event(session, room_id=room_id, type="approval_changed", data={"number": n, "action": "approve"})
    v2 = await ver_repo.get_version(session, room_id, n)
    return ver_svc.version_out(v2, {party.id: party.code})

@router.delete("/rooms/{room_id}/versions/{n}/approvals", status_code=204)
async def revoke(room_id: UUID, n: int, session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)]):
    if not ctx.can_approve:
        raise not_found()
    v = await ver_repo.get_version(session, room_id, n)
    if v is None:
        raise not_found()
    party = (await session.execute(select(Party).where(Party.room_id == room_id, Party.code == ctx.party))).scalar_one()
    for a in v.approvals or []:
        if a.party_id == party.id and a.revoked_at is None:
            await ver_repo.revoke_approval(session, a)
            await events_repo.append_event(session, room_id=room_id, type="approval_changed", data={"number": n, "action": "revoke"})
            return
    raise not_found()
