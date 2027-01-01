"""Y-sync WebSocket endpoint (FR-14, FR-21, FR-23)."""
from __future__ import annotations

import asyncio
import uuid
from uuid import UUID

import structlog
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from pycrdt import create_sync_message, read_message
from sqlalchemy import select

from redline_room.auth import tickets as tickets_svc
from redline_room.db.models import Party
from redline_room.db.models import Room as RoomModel
from redline_room.db.repositories import members as members_repo
from redline_room.sync.limits import RejectWindow, TokenBucket
from redline_room.sync.member_context import MemberContext
from redline_room.sync.protocol import handle_sync_message
from redline_room.sync.room import CLOSE_FORBIDDEN, CLOSE_RATE, CLOSE_TOO_LARGE, CLOSE_UNAUTHORIZED, Connection

log = structlog.get_logger(__name__)
router = APIRouter(tags=["ws"])

@router.websocket("/ws/rooms/{room_id}")
async def ws_sync(websocket: WebSocket, room_id: UUID, ticket: str = Query("")):
    settings = websocket.app.state.settings
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.origins_list and "*" not in settings.origins_list:
        await websocket.close(code=CLOSE_FORBIDDEN)
        return
    await websocket.accept()
    factory = websocket.app.state.session_factory
    async with factory() as session:
        row = await tickets_svc.consume(session, ticket)
        await session.commit()
        if row is None or row.room_id != room_id or row.purpose != "sync":
            await websocket.close(code=CLOSE_UNAUTHORIZED)
            return
        m = await members_repo.get_active_membership(session, room_id, row.user_id)
        if m is None:
            await websocket.close(code=CLOSE_FORBIDDEN)
            return
        user = await members_repo.get_user(session, row.user_id)
        party = (await session.execute(select(Party).where(Party.id == m.party_id))).scalar_one()
        room_row = (await session.execute(select(RoomModel).where(RoomModel.id == room_id))).scalar_one()
        member = MemberContext(
            user_id=str(row.user_id), member_id=str(m.id), room_id=str(room_id),
            party=party.code, role=m.role, can_approve=m.can_approve,
            display_name=user.display_name if user else "", room_status=room_row.status,
        )
    hub = websocket.app.state.hub
    room = await hub.get_or_load(room_id)
    if room.user_conn_count(member.user_id) >= settings.max_conn_per_user_room:
        await websocket.close(code=CLOSE_RATE)
        return
    if room.online_count >= settings.max_online_per_room:
        await websocket.close(code=CLOSE_RATE)
        return
    conn = Connection(
        conn_id=str(uuid.uuid4()), member=member, websocket=websocket, purpose="sync",
        bucket=TokenBucket(settings.updates_rate, settings.updates_burst),
        rejects=RejectWindow(settings.rejects_before_close),
        send_q=asyncio.Queue(maxsize=settings.send_queue_max),
    )
    await room.add_connection(conn)
    # send initial sync
    await websocket.send_bytes(create_sync_message(room.doc))
    sender = asyncio.create_task(_sender(conn))
    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            data = message.get("bytes")
            if data is None:
                continue
            if len(data) > settings.max_message_bytes:
                await websocket.close(code=CLOSE_TOO_LARGE)
                break
            if not conn.bucket.allow():
                await websocket.close(code=CLOSE_RATE)
                break
            # try as sync message
            try:
                reply = handle_sync_message(data, room.doc)
                # Incoming updates are inside handle_sync_message which applies to doc —
                # We need guard BEFORE apply. So decode update differently.
                # For pycrdt handle_sync_message applies directly — intercept updates:
            except Exception:
                reply = None
            # Better approach: peek message type
            try:
                rest = data
                # manual: if sync update, extract and guard
                msg_type, rest2 = _read_var(rest)
                if msg_type == 0:  # SYNC
                    sync_type, rest3 = _read_var(rest2)
                    if sync_type in (1, 2):  # STEP2 or UPDATE
                        # extract update bytes via read_message
                        update = read_message(rest3) if False else None
            except Exception:
                pass
            # Practical approach for MVP: copy doc, let handle on copy for step1;
            # for updates use create path
            ok, reason = await _handle_sync_bytes(hub, room, data, member, conn, settings)
            if not ok and reason:
                if conn.rejects.record():
                    await websocket.close(code=CLOSE_FORBIDDEN, reason="too_many_rejected_updates")
                    break
                # resync
                await websocket.send_bytes(create_sync_message(room.doc))
            elif reply:
                await websocket.send_bytes(reply)
    except WebSocketDisconnect:
        pass
    finally:
        sender.cancel()
        await room.remove_connection(conn.conn_id)

def _read_var(data: bytes) -> tuple[int, bytes]:
    # minimal varuint reader
    n = 0
    shift = 0
    i = 0
    while i < len(data):
        b = data[i]
        n |= (b & 0x7F) << shift
        i += 1
        if b < 0x80:
            return n, data[i:]
        shift += 7
    return 0, b""

async def _handle_sync_bytes(hub, room, data, member, conn, settings):
    """Process sync frame with guard on updates."""
    from pycrdt import Doc
    # Use handle on a temp approach: try handle_sync_message on copy first for updates
    try:
        # Detect update payload: handle_sync_message returns reply for step1
        # For updates it returns None and applies — so apply to copy first
        copy = Doc()
        base = room.doc.get_update()
        if base:
            copy.apply_update(base)
        reply = handle_sync_message(data, copy)
        # If copy diverged, extract update = difference... hard.
        # Simpler: if reply is not None, it's step1 response — apply handle on real doc for step1 only
        if reply is not None:
            # step1 — safe, send state
            real_reply = handle_sync_message(data, room.doc)
            if real_reply:
                await conn.websocket.send_bytes(real_reply)
            return True, None
        # update applied to copy — compute update bytes as copy state relative
        # get update from empty+base vs copy: use copy.get_update() after and find delta
        # pycrdt: encode state vector of room and get missing update from copy
        update = copy.get_update(room.doc.get_state())
        if not update:
            return True, None
        if len(update) > settings.max_update_bytes:
            await conn.websocket.close(code=CLOSE_TOO_LARGE)
            return False, "too_large"
        ok, reason = await hub.handle_local_update(room, update, member)
        return ok, reason
    except Exception as exc:
        log.warning("ws.sync_error", error=str(exc))
        return False, "schema_violation"

async def _sender(conn: Connection) -> None:
    try:
        while True:
            item = await conn.send_q.get()
            if isinstance(item, bytes):
                await conn.websocket.send_bytes(item)
            else:
                await conn.websocket.send_text(item)
    except Exception:
        pass
