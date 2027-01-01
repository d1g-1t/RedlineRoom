"""Accept/reject suggestion transactions (FR-11, FR-12)."""

from __future__ import annotations

import json
from typing import Any, Literal

from pycrdt import Array, Doc, Map, Text

from redline_room.doc.views import list_suggestions


def _attr_payload(raw: Any) -> dict[str, Any] | None:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def _parse_suggested(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
    return raw if isinstance(raw, dict) else None


def resolve_suggestion(doc: Doc, suggestion_id: str, action: Literal["accept", "reject"]) -> bool:
    """Apply accept/reject for one suggestion id. Returns False if not found."""
    found = False
    clauses = doc.get("clauses", type=Array)

    # Structural suggestions
    to_remove: list[int] = []
    with doc.transaction():
        for i, clause in enumerate(list(clauses)):
            if not isinstance(clause, Map):
                continue
            sug = _parse_suggested(clause.get("suggested"))
            if sug and sug.get("id") == suggestion_id:
                found = True
                op = sug.get("op")
                if action == "accept":
                    if op == "ins":
                        clause["suggested"] = None  # type: ignore[assignment]
                    elif op == "del":
                        to_remove.append(i)
                else:  # reject
                    if op == "ins":
                        to_remove.append(i)
                    elif op == "del":
                        clause["suggested"] = None  # type: ignore[assignment]

        for i in reversed(to_remove):
            del clauses[i]

        # Text attribute suggestions
        for clause in clauses:
            if not isinstance(clause, Map):
                continue
            for field_name in ("heading", "body"):
                text = clause.get(field_name)
                if not isinstance(text, Text):
                    continue
                if _resolve_text_suggestion(text, suggestion_id, action):
                    found = True
    return found


def _resolve_text_suggestion(
    text: Text, suggestion_id: str, action: Literal["accept", "reject"]
) -> bool:
    """Mutate text in-place for matching suggestion ranges. Caller must be in transaction."""
    # Collect ranges first
    ranges: list[tuple[int, int, str, dict[str, Any]]] = []
    pos = 0
    for chunk, attrs in text.diff():
        length = len(chunk)
        attrs = attrs or {}
        for op in ("ins", "del"):
            if op not in attrs:
                continue
            payload = _attr_payload(attrs[op])
            if payload and payload.get("id") == suggestion_id:
                ranges.append((pos, pos + length, op, dict(attrs)))
        pos += length

    if not ranges:
        return False

    # Process from end so indices stay valid
    for start, end, op, attrs in sorted(ranges, key=lambda r: r[0], reverse=True):
        if action == "accept":
            if op == "ins":
                # strip ins attr — keep text
                _strip_attr(text, start, end, "ins")
            elif op == "del":
                # delete the range
                del text[start:end]
        else:  # reject
            if op == "ins":
                del text[start:end]
            elif op == "del":
                _strip_attr(text, start, end, "del")
    return True


def _strip_attr(text: Text, start: int, end: int, key: str) -> None:
    """Remove a formatting attribute from a range by re-applying other attrs without key."""
    # pycrdt: format(start, end, attrs) merges; to clear, set to None if supported
    # Observation: use format with empty / None
    try:
        text.format(start, end, {key: None})  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001
        # Fallback: delete and re-insert without the attr
        chunk = str(text)[start:end]
        other: dict[str, Any] = {}
        # gather other attrs from first diff covering start
        pos = 0
        for c, attrs in text.diff():
            length = len(c)
            if pos <= start < pos + length:
                other = {k: v for k, v in (attrs or {}).items() if k != key}
                break
            pos += length
        del text[start:end]
        if other:
            text.insert(start, chunk, attrs=other)
        else:
            text.insert(start, chunk)


def resolve_batch(
    doc: Doc,
    *,
    action: Literal["accept", "reject"],
    ids: list[str] | None = None,
    author: str | None = None,
    party: str | None = None,
) -> list[str]:
    suggestions = list_suggestions(doc)
    targets = suggestions
    if ids is not None:
        id_set = set(ids)
        targets = [s for s in targets if s.id in id_set]
    if author is not None:
        targets = [s for s in targets if s.author == author]
    if party is not None:
        targets = [s for s in targets if s.party == party]
    resolved: list[str] = []
    for s in targets:
        if resolve_suggestion(doc, s.id, action):
            resolved.append(s.id)
    return resolved
