"""Minimal Python WS client for manual § 9 checks."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from uuid import uuid4

from pycrdt import Array, Doc, Map, Text, create_sync_message, create_update_message, handle_sync_message


async def run(args: argparse.Namespace) -> int:
    import httpx
    import websockets

    base = args.url.rstrip("/")
    # REST base: derive http from ws
    http_base = base.replace("ws://", "http://").replace("wss://", "https://")
    # If pointing at app port, use it for REST too
    async with httpx.AsyncClient(base_url=http_base, timeout=30) as client:
        r = await client.post(
            f"/api/v1/rooms/{args.room}/ws-tickets",
            headers={"Authorization": f"Bearer {args.token}"},
            json={"purpose": "sync"},
        )
        r.raise_for_status()
        ticket = r.json()["ticket"]

    ws_url = f"{base}/ws/rooms/{args.room}?ticket={ticket}"
    doc = Doc()
    async with websockets.connect(ws_url) as ws:
        await ws.send(create_sync_message(doc))
        raw = await asyncio.wait_for(ws.recv(), timeout=10)
        if isinstance(raw, bytes):
            handle_sync_message(raw, doc)

        if args.watch:
            print("watching…", flush=True)
            while True:
                msg = await ws.recv()
                if isinstance(msg, bytes):
                    handle_sync_message(msg, doc)
                    print("update received; clauses=", len(doc.get("clauses", type=Array)), flush=True)

        if args.suggest_insert:
            clause_idx, offset, text = _parse_insert(args.suggest_insert)
            await _suggest_insert(ws, doc, clause_idx, int(offset), text, args)
            print("suggest-insert sent", flush=True)

        if args.direct_delete:
            clause_idx, start, end = args.direct_delete.split(":")
            await _direct_delete(ws, doc, int(clause_idx) - 1, int(start), int(end))
            # wait briefly for reject event on events channel — print note
            print("direct-delete sent (expect reject for suggester)", flush=True)
            await asyncio.sleep(1)
    return 0


def _parse_insert(spec: str) -> tuple[int, str, str]:
    # "1:0:Synthetic "
    parts = spec.split(":", 2)
    return int(parts[0]) - 1, parts[1], parts[2]


async def _suggest_insert(ws, doc: Doc, clause_idx: int, offset: int, text: str, args: argparse.Namespace) -> None:
    # Need author from token — client cannot decode easily; use placeholder author from env
    # For demo, author must match member — seed uses carol's user id in suggestions via server guard.
    # Here we build update locally; server will reject if author wrong.
    # Fetch /document first? Skip — use fake then rely on server.
    clauses = doc.get("clauses", type=Array)
    if clause_idx >= len(clauses):
        print("clause missing; sync incomplete", file=sys.stderr)
        return
    clause = clauses[clause_idx]
    assert isinstance(clause, Map)
    body = clause.get("body")
    assert isinstance(body, Text)
    payload = json.dumps(
        {
            "id": str(uuid4()),
            "author": args.author or "unknown",
            "party": args.party or "supplier",
            "at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        },
        separators=(",", ":"),
    )
    with doc.transaction():
        body.insert(offset, text, attrs={"ins": payload})
    update = doc.get_update()
    # send as sync update message — full state works as merge
    await ws.send(create_update_message(update))


async def _direct_delete(ws, doc: Doc, clause_idx: int, start: int, end: int) -> None:
    clauses = doc.get("clauses", type=Array)
    clause = clauses[clause_idx]
    assert isinstance(clause, Map)
    body = clause.get("body")
    assert isinstance(body, Text)
    with doc.transaction():
        del body[start:end]
    await ws.send(create_update_message(doc.get_update()))


def main() -> None:
    p = argparse.ArgumentParser(description="RedlineRoom Python demo client")
    p.add_argument("--url", required=True, help="ws://host:port")
    p.add_argument("--room", required=True)
    p.add_argument("--token", required=True, help="PASETO bearer for REST ticket")
    p.add_argument("--suggest-insert", default=None)
    p.add_argument("--direct-delete", default=None)
    p.add_argument("--watch", action="store_true")
    p.add_argument("--author", default=None)
    p.add_argument("--party", default=None)
    args = p.parse_args()
    raise SystemExit(asyncio.run(run(args)))


if __name__ == "__main__":
    main()
