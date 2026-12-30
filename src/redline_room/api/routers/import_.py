"""Import JSON/DOCX (FR-13)."""
from __future__ import annotations
from typing import Annotated, Any
from uuid import UUID
from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from redline_room.api.errors import conflict, not_found, payload_too_large
from redline_room.auth.deps import get_session, require_member
from redline_room.doc.views import accepted_view
from redline_room.export.docx_import import document_is_empty, import_docx, import_template, load_template_json
from redline_room.sync.member_context import MemberContext

router = APIRouter(tags=["import"])

@router.post("/rooms/{room_id}/import")
async def import_document(
    room_id: UUID, request: Request,
    session: Annotated[AsyncSession, Depends(get_session)],
    ctx: Annotated[MemberContext, Depends(require_member)],
    file: UploadFile | None = File(None),
):
    if ctx.role != "owner":
        raise not_found()
    settings = request.app.state.settings
    hub = request.app.state.hub
    room = await hub.get_or_load(room_id)
    if not document_is_empty(room.doc):
        raise conflict("document_not_empty", "Document already has clauses")
    content_type = request.headers.get("content-type", "")
    if file is not None:
        data = await file.read()
        if len(data) > settings.import_max_bytes:
            raise payload_too_large()
        name = file.filename or ""
        if name.endswith(".json") or (file.content_type or "").endswith("json"):
            tmpl = load_template_json(data)
            warnings = import_template(room.doc, tmpl, room_id=str(room_id))
        else:
            warnings = import_docx(room.doc, data, room_id=str(room_id))
    else:
        body = await request.body()
        if len(body) > settings.import_max_bytes:
            raise payload_too_large()
        tmpl = load_template_json(body)
        warnings = import_template(room.doc, tmpl, room_id=str(room_id))
    update = room.doc.get_update()
    seq = await hub.persist_and_notify(room, update, ctx)
    room.last_seq = seq
    clauses = accepted_view(room.doc)
    return {
        "clauses": [{"id": c.id, "number": c.number, "heading": c.heading, "body": c.body} for c in clauses],
        "warnings": warnings,
    }
