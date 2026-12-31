"""Rooms REST (FR-1, FR-5, FR-6)."""
from __future__ import annotations
import uuid
from typing import Annotated, Any
from uuid import UUID
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import conflict, not_found
from redline_room.api.schemas.common import RoomCreate, RoomOut, PartyOut, ApprovalStatusOut
from redline_room.auth.deps import current_user, get_session, require_member
from redline_room.db.models import Party
from redline_room.db.repositories import events as events_repo
from redline_room.db.repositories import members as members_repo
from redline_room.db.repositories import rooms as rooms_repo
from redline_room.doc.schema import ensure_empty_doc
from redline_room.sync.member_context import MemberContext
from pycrdt import Doc

router = APIRouter(tags=["rooms"])

@router.post("/rooms", status_code=201)
async def create_room(
    body: RoomCreate,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[dict[str, Any], Depends(current_user)],
) -> dict:
    settings = request.app.state.settings
    if not (settings.parties_min <= len(body.parties) <= settings.parties_max):
        raise conflict("invalid_parties", "party count out of range")
    codes = [p.code for p in body.parties]
    if len(codes) != len(set(codes)):
        raise conflict("duplicate_party", "party codes must be unique")
    if body.my_party not in codes:
        raise conflict("invalid_party", "my_party must be one of parties")
    room = await rooms_repo.create_room(session, title=body.title, created_by=user["id"])
    party_map = {}
    for p in body.parties:
        party = Party(room_id=room.id, code=p.code, name=p.name)
        session.add(party)
        await session.flush()
        party_map[p.code] = party
    await members_repo.add_membership(
        session, room_id=room.id, user_id=user["id"], party_id=party_map[body.my_party].id, role="owner", can_approve=True
    )
    await events_repo.append_event(session, room_id=room.id, type="room_created", data={"title": body.title})
    # seed empty doc snapshot via hub
    hub = request.app.state.hub
    r = await hub.get_or_load(room.id, title=body.title)
    ensure_empty_doc(r.doc, room_id=str(room.id), title=body.title)
    return {
        "id": room.id, "title": room.title, "status": room.status,
        "parties": [{"code": p.code, "name": p.name} for p in body.parties],
        "approval_status": {"agreed_version": None, "current_matches_agreed": False},
    }

@router.get("/rooms")
async def list_rooms(
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[dict[str, Any], Depends(current_user)],
) -> list[dict]:
    rooms = await rooms_repo.list_user_rooms(session, user["id"])
    out = []
    for room in rooms:
        out.append({
            "id": room.id, "title": room.title, "status": room.status,
            "parties": [{"code": p.code, "name": p.name} for p in room.parties],
        })
    return out

@router.get("/rooms/{room_id}")
async def get_room(
    room_id: UUID,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> dict:
    room = await rooms_repo.get_room(session, room_id)
    if room is None:
        raise not_found()
    return {
        "id": room.id, "title": room.title, "status": room.status,
        "parties": [{"code": p.code, "name": p.name} for p in room.parties],
        "approval_status": {"agreed_version": None, "current_matches_agreed": False},
    }

@router.post("/rooms/{room_id}:close")
async def close_room(
    room_id: UUID,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> dict:
    if ctx.role != "owner":
        raise not_found()
    room = await rooms_repo.get_room(session, room_id)
    assert room
    await rooms_repo.set_status(session, room, "closed")
    await events_repo.append_event(session, room_id=room_id, type="room_status_changed", data={"status": "closed"})
    return {"id": room.id, "status": "closed"}

@router.post("/rooms/{room_id}:reopen")
async def reopen_room(
    room_id: UUID,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> dict:
    if ctx.role != "owner":
        raise not_found()
    room = await rooms_repo.get_room(session, room_id)
    assert room
    await rooms_repo.set_status(session, room, "open")
    await events_repo.append_event(session, room_id=room_id, type="room_status_changed", data={"status": "open"})
    return {"id": room.id, "status": "open"}
