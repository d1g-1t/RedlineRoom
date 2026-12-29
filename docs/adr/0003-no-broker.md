# ADR 0003 — No Redis/Celery broker

## Status

Accepted (TZ § 6.7)

## Context

Portfolio already shows Celery+Redis elsewhere. RedlineRoom needs multi-instance fan-out and light periodic jobs only.

## Decision

- Fan-out: PostgreSQL `LISTEN/NOTIFY` with payload `room_id:seq:instance_id`.
- Jobs: lifespan task group + `pg_try_advisory_lock` (compaction, TTL cleanup).

## Consequences

No Redis dependency; NOTIFY payload must stay small (< 8000 bytes; we keep < 200).
