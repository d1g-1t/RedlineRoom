# ADR 0001 — CRDT (Yjs/pycrdt) instead of OT

## Status

Accepted (TZ § 6.2)

## Context

Real-time contract redlining needs concurrent edits, track-changes attributes, reconnect, and multi-instance fan-out.

## Decision

Use Yjs-compatible CRDT via **pycrdt 0.14.x** (yrs). Updates are commutative; formatting attributes carry `ins`/`del` suggestion metadata.

## Consequences

- Convergence without a single ordering leader → Postgres LISTEN/NOTIFY fan-out works.
- Authorization is harder: binary updates must be applied to a copy and compared via views (`UpdateGuard`).
- Tombstones grow → compaction snapshots (FR-28).
