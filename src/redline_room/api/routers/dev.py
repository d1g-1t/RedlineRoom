"""Dev-only token endpoint."""
from __future__ import annotations
from typing import Annotated, Any
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.schemas.common import DevTokenIn
from redline_room.auth import paseto
from redline_room.auth.deps import get_session
from redline_room.db.repositories import members as members_repo

router = APIRouter(tags=["dev"])

@router.post("/dev/token")
async def dev_token(
    body: DevTokenIn, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict[str, Any]:
    settings = request.app.state.settings
    user = await members_repo.get_user_by_email(session, body.email)
    if user is None:
        user = await members_repo.create_user(
            session, email=body.email, display_name=body.display_name or body.email.split("@")[0]
        )
    token = paseto.issue_token(
        secret_paserk=settings.paseto_secret_key, sub=str(user.id), ttl_seconds=settings.rest_token_ttl
    )
    return {"token": token, "user_id": str(user.id), "email": user.email}
