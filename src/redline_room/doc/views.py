"""Pure view functions over Y.Doc (FR-8, FR-10)."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from typing import Any, Literal

from pycrdt import Array, Doc, Map, Text

from redline_room.doc.types import ClauseView, Suggestion


def _nfc(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    return s.replace("\r\n", "\n").replace("\r", "\n")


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


def _render_text(text: Text, mode: Literal["accepted", "proposed"]) -> str:
    """Render Y.Text applying ins/del according to view mode."""
    parts: list[str] = []
    for chunk, attrs in text.diff():
        attrs = attrs or {}
        has_ins = "ins" in attrs
        has_del = "del" in attrs
        if mode == "accepted":
            # exclude insertions, keep deletions as normal text
            if has_ins:
                continue
            parts.append(chunk)
        else:
            # proposed: include insertions, exclude deletions
            if has_del and not has_ins:
                continue
            parts.append(chunk)
    return "".join(parts)


def _parse_suggested(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def _iter_clauses(doc: Doc) -> list[Map]:
    clauses = doc.get("clauses", type=Array)
    return [c for c in clauses if isinstance(c, Map)]


def _clause_visible(clause: Map, mode: Literal["accepted", "proposed"]) -> bool:
    if clause.get("deleted") is True:
        return False
    sug = _parse_suggested(clause.get("suggested"))
    if sug is None:
        return True
    op = sug.get("op")
    if mode == "accepted":
        # exclude structural inserts, include structural deletes
        return op != "ins"
    # proposed: include inserts, exclude deletes
    return op != "del"


def _view(doc: Doc, mode: Literal["accepted", "proposed"]) -> list[ClauseView]:
    out: list[ClauseView] = []
    number = 0
    for clause in _iter_clauses(doc):
        if not _clause_visible(clause, mode):
            continue
        number += 1
        cid = str(clause.get("id") or "")
        heading_t = clause.get("heading")
        body_t = clause.get("body")
        heading = _render_text(heading_t, mode) if isinstance(heading_t, Text) else ""
        body = _render_text(body_t, mode) if isinstance(body_t, Text) else ""
        out.append(
            ClauseView(
                id=cid,
                number=number,
                heading=_nfc(heading),
                body=_nfc(body),
                deleted=False,
            )
        )
    return out


def accepted_view(doc: Doc) -> list[ClauseView]:
    return _view(doc, "accepted")


def proposed_view(doc: Doc) -> list[ClauseView]:
    return _view(doc, "proposed")


def list_suggestions(doc: Doc) -> list[Suggestion]:
    by_id: dict[str, Suggestion] = {}
    for clause in _iter_clauses(doc):
        cid = str(clause.get("id") or "")
        sug = _parse_suggested(clause.get("suggested"))
        if sug and isinstance(sug.get("id"), str):
            sid = sug["id"]
            by_id[sid] = Suggestion(
                id=sid,
                op=sug.get("op", "ins"),  # type: ignore[arg-type]
                author=str(sug.get("author", "")),
                party=str(sug.get("party", "")),
                at=str(sug.get("at", "")),
                clause_id=cid,
                field="structure",
                text="",
            )
        for field_name in ("heading", "body"):
            text = clause.get(field_name)
            if not isinstance(text, Text):
                continue
            pos = 0
            for chunk, attrs in text.diff():
                length = len(chunk)
                attrs = attrs or {}
                for op in ("ins", "del"):
                    if op not in attrs:
                        continue
                    payload = _attr_payload(attrs[op])
                    if not payload or "id" not in payload:
                        continue
                    sid = str(payload["id"])
                    existing = by_id.get(sid)
                    if existing is None:
                        by_id[sid] = Suggestion(
                            id=sid,
                            op=op,  # type: ignore[arg-type]
                            author=str(payload.get("author", "")),
                            party=str(payload.get("party", "")),
                            at=str(payload.get("at", "")),
                            clause_id=cid,
                            field=field_name,  # type: ignore[arg-type]
                            text=chunk,
                            start=pos,
                            end=pos + length,
                        )
                    else:
                        by_id[sid] = Suggestion(
                            id=existing.id,
                            op=existing.op,
                            author=existing.author,
                            party=existing.party,
                            at=existing.at,
                            clause_id=existing.clause_id,
                            field=existing.field,
                            text=existing.text + chunk,
                            start=existing.start,
                            end=pos + length,
                        )
                pos += length
    return list(by_id.values())


def canonical_bytes(view: list[ClauseView]) -> bytes:
    obj = [
        {
            "body": _nfc(c.body),
            "heading": _nfc(c.heading),
            "id": c.id,
            "number": c.number,
        }
        for c in view
    ]
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return text.encode("utf-8")


def content_sha256(view: list[ClauseView]) -> str:
    return hashlib.sha256(canonical_bytes(view)).hexdigest()
