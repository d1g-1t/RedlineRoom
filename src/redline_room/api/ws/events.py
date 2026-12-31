"""Events WebSocket channel (FR-22)."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Query, WebSocket
from sqlalchemy import select

from redline_room.auth import tickets as tickets_svc
from redline_room.db.models import Party
from redline_room.db.models import Room as RoomModel
from redline_room.db.repositories import members as members_repo
from redline_room.sync.limits import RejectWindow, TokenBucket
from redline_room.sync.member_context import MemberContext
from redline_room.sync.room import CLOSE_FORBIDDEN, CLOSE_UNAUTHORIZED, Connection

router = APIRouter(tags=["ws-events"])


@router.websocket("/ws/rooms/{room_id}/events")
async def ws_events(websocket: WebSocket, room_id: UUID, ticket: str = Query("")) -> None:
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
        if row is None or row.room_id != room_id or row.purpose != "events":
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
            user_id=str(row.user_id),
            member_id=str(m.id),
            room_id=str(room_id),
            party=party.code,
            role=m.role,
            can_approve=m.can_approve,
            display_name=user.display_name if user else "",
            room_status=room_row.status,
        )
    hub = websocket.app.state.hub
    room = await hub.get_or_load(room_id)
    conn = Connection(
        conn_id=str(uuid.uuid4()),
        member=member,
        websocket=websocket,
        purpose="events",
        bucket=TokenBucket(settings.updates_rate, settings.updates_burst),
        rejects=RejectWindow(settings.rejects_before_close),
        send_q=asyncio.Queue(maxsize=settings.send_queue_max),
    )
    await room.add_connection(conn)
    sender = asyncio.create_task(_sender(conn))
    # Ack so clients know registration finished before relying on fan-out.
    await conn.send_q.put(
        json.dumps(
            {
                "type": "connected",
                "room_id": str(room_id),
                "at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                "data": {"purpose": "events"},
            },
            ensure_ascii=False,
        )
    )
    try:
        while True:
            msg = await websocket.receive()
            if msg.get("type") == "websocket.disconnect":
                break
    except Exception:  # noqa: BLE001
        pass
    finally:
        sender.cancel()
        await room.remove_connection(conn.conn_id)


async def _sender(conn: Connection) -> None:
    try:
        while True:
            item = await conn.send_q.get()
            if isinstance(item, bytes):
                await conn.websocket.send_bytes(item)
            else:
                await conn.websocket.send_text(str(item))
    except Exception:  # noqa: BLE001
        pass
