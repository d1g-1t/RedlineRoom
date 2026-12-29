# ADR 0002 — Own RoomHub (not pycrdt-websocket)

## Status

Accepted (TZ § 6.3)

## Context

`pycrdt-websocket` YRoom applies client updates without a hook to reject them, filter events by party, or rewrite awareness.

## Decision

Implement a thin `RoomHub` / `Room` on top of pycrdt sync primitives only. Do **not** depend on `pycrdt-websocket` or `pycrdt-store`.

## Consequences

~few hundred lines of sync code; full control for FR-15–FR-23.
