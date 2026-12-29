# Architecture

See README mermaid diagrams and ADRs:

- [ADR 0001 — CRDT vs OT](adr/0001-crdt-vs-ot.md)
- [ADR 0002 — Own RoomHub](adr/0002-own-room-hub.md)
- [ADR 0003 — No message broker](adr/0003-no-broker.md)

## Layers

```
api/ → services (versions, comments, export) → sync/ (guard, hub) → doc/ (pure) → db/
```

`doc/` and content hashing are pure (no I/O). `UpdateGuard` depends only on `doc/`.
