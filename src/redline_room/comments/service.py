"""Comments with visibility isolation (FR-37–FR-40)."""
from __future__ import annotations
import uuid
from datetime import UTC, datetime
from uuid import UUID
from pycrdt import Array, Doc, Map, Text
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import conflict, forbidden, not_found
from redline_room.db.models import Comment
from redline_room.db.repositories import comments as comments_repo
from redline_room.doc.anchors import encode_sticky, resolve_range
from redline_room.sync.member_context import MemberContext

COMMENT_ROLES = {"owner", "editor", "suggester", "commenter"}

def can_see(comment: Comment, party_id: UUID) -> bool:
    if comment.visibility == "shared":
        return True
    return comment.party_id == party_id

async def create(
    session: AsyncSession, *, room_id: UUID, doc: Doc, member: MemberContext, party_id: UUID,
    clause_id: UUID, start: int, end: int, body: str, visibility: str, thread_id: UUID | None,
    field: str, body_max: int, quote_max: int,
) -> Comment:
    if member.role not in COMMENT_ROLES:
        raise forbidden("role_forbidden", "cannot comment")
    if len(body) > body_max:
        raise conflict("body_too_long", "body too long")
    if thread_id:
        parent = await comments_repo.get_comment(session, thread_id)
        if parent is None or not can_see(parent, party_id):
            raise not_found("Not found")
        if parent.visibility == "internal" and visibility == "shared":
            raise conflict("visibility_mismatch", "cannot reply shared to internal")
        visibility = parent.visibility
    text = _get_text(doc, str(clause_id), field)
    if text is None:
        raise not_found("clause not found")
    quote = str(text)[start:end][:quote_max]
    a_start = encode_sticky(text, start)
    a_end = encode_sticky(text, end)
    return await comments_repo.create_comment(
        session,
        room_id=room_id, clause_id=clause_id, anchor_start=a_start, anchor_end=a_end,
        quote=quote, visibility=visibility, party_id=party_id, author_id=UUID(member.user_id),
        thread_id=thread_id, body=body,
    )

def _get_text(doc: Doc, clause_id: str, field: str) -> Text | None:
    clauses = doc.get("clauses", type=Array)
    for c in clauses:
        if isinstance(c, Map) and str(c.get("id")) == clause_id:
            t = c.get(field)
            return t if isinstance(t, Text) else None
    return None

def to_out(comment: Comment, doc: Doc, party_code: str) -> dict:
    state, start, end = resolve_range(doc, str(comment.clause_id), "body", comment.anchor_start, comment.anchor_end)
    return {
        "id": comment.id,
        "clause_id": comment.clause_id,
        "body": comment.body,
        "visibility": comment.visibility,
        "party": party_code,
        "author": str(comment.author_id),
        "quote": comment.quote,
        "anchor_state": state,
        "current_range": [start, end] if start is not None and end is not None else None,
        "thread_id": comment.thread_id,
        "resolved_at": comment.resolved_at,
    }
