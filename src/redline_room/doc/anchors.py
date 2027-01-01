"""Sticky index encode/decode/resolve for comments (FR-39)."""

from __future__ import annotations

from typing import Literal

from pycrdt import Doc, StickyIndex, Text


def encode_sticky(text: Text, index: int, *, assoc: int = 0) -> bytes:
    si = StickyIndex.new(text, index, assoc=assoc)
    return si.encode()


def decode_sticky(data: bytes) -> StickyIndex:
    return StickyIndex.decode(data)


def resolve_range(
    doc: Doc,
    clause_id: str,
    field: Literal["heading", "body"],
    start_bytes: bytes,
    end_bytes: bytes,
) -> tuple[str, int | None, int | None]:
    """Return (anchor_state, start, end)."""
    from pycrdt import Array, Map

    clauses = doc.get("clauses", type=Array)
    clause: Map | None = None
    for c in clauses:
        if isinstance(c, Map) and str(c.get("id")) == clause_id:
            clause = c
            break
    if clause is None:
        return "clause_removed", None, None

    text = clause.get(field)
    if not isinstance(text, Text):
        return "orphaned", None, None

    try:
        start_si = StickyIndex.decode(start_bytes)
        end_si = StickyIndex.decode(end_bytes)
        start = start_si.get_index()
        end = end_si.get_index()
    except Exception:  # noqa: BLE001
        return "orphaned", None, None

    length = len(str(text))
    if start is None or end is None:
        return "orphaned", None, None
    if start < 0 or end < 0 or start > length or end > length or start > end:
        return "orphaned", None, None
    if start == end == 0 and length == 0:
        return "ok", start, end
    # Fully deleted range often collapses; treat equal markers on empty remnant as orphaned
    # when original quote length unknown — caller may override.
    return "ok", start, end
