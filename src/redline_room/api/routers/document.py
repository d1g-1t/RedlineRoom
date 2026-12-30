"""Document views REST."""
from __future__ import annotations
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request
from redline_room.auth.deps import require_member
from redline_room.doc.views import accepted_view, list_suggestions, proposed_view
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["document"])

@router.get("/rooms/{room_id}/document")
async def get_document(
    room_id: UUID, request: Request,
    ctx: Annotated[MemberContext, Depends(require_member)],
    view: Literal["accepted", "proposed"] = Query("accepted"),
) -> dict:
    room = await request.app.state.hub.get_or_load(room_id)
    clauses = accepted_view(room.doc) if view == "accepted" else proposed_view(room.doc)
    return {"clauses": [{"id": c.id, "number": c.number, "heading": c.heading, "body": c.body} for c in clauses]}

@router.get("/rooms/{room_id}/suggestions")
async def get_suggestions(
    room_id: UUID, request: Request,
    ctx: Annotated[MemberContext, Depends(require_member)],
) -> list[dict]:
    room = await request.app.state.hub.get_or_load(room_id)
    return [
        {"id": s.id, "op": s.op, "author": s.author, "party": s.party, "at": s.at, "clause_id": s.clause_id, "text": s.text}
        for s in list_suggestions(room.doc)
    ]
