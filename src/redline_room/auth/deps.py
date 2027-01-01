"""FastAPI auth dependencies."""
from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from redline_room.api.errors import forbidden, not_found, unauthorized
from redline_room.auth import paseto
from redline_room.config import Settings
from redline_room.db.models import Party
from redline_room.db.repositories import members as members_repo
from redline_room.sync.member_context import MemberContext


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory = request.app.state.session_factory
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def current_user(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    auth = request.headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        raise unauthorized("missing bearer token")
    token = auth[7:].strip()
    try:
        payload = paseto.verify_token(public_paserk=settings.paseto_public_key, token=token)
    except Exception as exc:  # noqa: BLE001
        raise unauthorized("invalid token") from exc
    user_id = uuid.UUID(str(payload["sub"]))
    user = await members_repo.get_user(session, user_id)
    if user is None or not user.is_active:
        raise unauthorized("user not found")
    return {"id": user.id, "email": user.email, "display_name": user.display_name, "user": user}


async def require_member(
    room_id: uuid.UUID,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    user: Annotated[dict[str, Any], Depends(current_user)],
) -> MemberContext:
    from redline_room.db.repositories import rooms as rooms_repo

    room = await rooms_repo.get_room(session, room_id)
    if room is None:
        raise not_found("Not found")
    m = await members_repo.get_active_membership(session, room_id, user["id"])
    if m is None:
        raise not_found("Not found")
    q = await session.execute(select(Party).where(Party.id == m.party_id))
    party = q.scalar_one()
    return MemberContext(
        user_id=str(user["id"]),
        member_id=str(m.id),
        room_id=str(room_id),
        party=party.code,
        role=m.role,  # type: ignore[arg-type]
        can_approve=m.can_approve,
        display_name=user["display_name"],
        room_status=room.status,  # type: ignore[arg-type]
    )


def require_roles(*roles: str):
    async def _inner(ctx: Annotated[MemberContext, Depends(require_member)]) -> MemberContext:
        if ctx.role not in roles:
            raise forbidden("role_forbidden", f"requires one of {roles}")
        return ctx

    return _inner
