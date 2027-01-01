"""DOCX export clean/redline (FR-41)."""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from docx import Document
from lxml import etree
from pycrdt import Array, Doc, Map, Text

from redline_room.doc.types import ClauseView
from redline_room.doc.views import accepted_view, list_suggestions
from redline_room.export import ooxml
from redline_room.legal.notices import FR36_NOTICE


def export_docx(
    doc: Doc,
    *,
    mode: str = "clean",
    comments: list[dict[str, Any]] | None = None,
    include_internal: bool = False,
    caller_party: str | None = None,
    content_sha256: str | None = None,
    approvals: list[str] | None = None,
) -> bytes:
    document = Document()
    rev_id = 1
    comment_id = 0
    comment_parts: list[dict] = []

    if mode == "clean":
        for clause in accepted_view(doc):
            document.add_heading(f"{clause.number}. {clause.heading}", level=2)
            document.add_paragraph(clause.body)
    else:
        # redline: walk text diffs with ins/del
        clauses = doc.get("clauses", type=Array)
        number = 0
        for clause in clauses:
            if not isinstance(clause, Map):
                continue
            sug = clause.get("suggested")
            if isinstance(sug, str):
                try:
                    data = json.loads(sug)
                    if data.get("op") == "ins":
                        continue  # skip structural inserts in numbering for accepted-ish
                except json.JSONDecodeError:
                    pass
            if clause.get("deleted") is True:
                continue
            number += 1
            heading = clause.get("heading")
            body = clause.get("body")
            h = str(heading) if isinstance(heading, Text) else ""
            document.add_heading(f"{number}. {h}", level=2)
            p = document.add_paragraph()
            if isinstance(body, Text):
                rev_id = _append_redline_runs(p, body, rev_id)

    # comments
    for c in comments or []:
        if c.get("visibility") == "internal":
            if not include_internal or c.get("party") != caller_party:
                continue
        comment_id += 1
        comment_parts.append(
            {
                "id": comment_id,
                "author": c.get("author", "user"),
                "date": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                "body": c.get("body", ""),
            }
        )

    # footnote notice FR-36
    document.add_paragraph("")
    note = document.add_paragraph()
    note.add_run(FR36_NOTICE)
    if content_sha256:
        note.add_run(f"\ncontent_sha256={content_sha256}")
    if approvals:
        note.add_run("\napprovals: " + ", ".join(approvals))

    buf = io.BytesIO()
    document.save(buf)
    data = buf.getvalue()

    if comment_parts:
        data = _inject_comments(data, comment_parts)
    return data


def _append_redline_runs(paragraph: Any, text: Text, rev_id: int) -> int:
    for chunk, attrs in text.diff():
        attrs = attrs or {}
        if "ins" in attrs:
            payload = attrs["ins"]
            if isinstance(payload, str):
                try:
                    meta = json.loads(payload)
                except json.JSONDecodeError:
                    meta = {}
            else:
                meta = payload if isinstance(payload, dict) else {}
            author = str(meta.get("author", "unknown"))
            date = str(meta.get("at", datetime.now(UTC).isoformat().replace("+00:00", "Z")))
            el = ooxml.make_ins(chunk, rev_id=rev_id, author=author, date=date)
            paragraph._p.append(el)
            rev_id += 1
        elif "del" in attrs:
            payload = attrs["del"]
            if isinstance(payload, str):
                try:
                    meta = json.loads(payload)
                except json.JSONDecodeError:
                    meta = {}
            else:
                meta = payload if isinstance(payload, dict) else {}
            author = str(meta.get("author", "unknown"))
            date = str(meta.get("at", datetime.now(UTC).isoformat().replace("+00:00", "Z")))
            el = ooxml.make_del(chunk, rev_id=rev_id, author=author, date=date)
            paragraph._p.append(el)
            rev_id += 1
        else:
            paragraph.add_run(chunk)
    return rev_id


def _inject_comments(docx_bytes: bytes, comments: list[dict]) -> bytes:
    """Add comments.xml part to an existing docx (best-effort)."""
    import zipfile

    comments_xml = ooxml.make_comments_xml(comments)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(docx_bytes), "r") as zin, zipfile.ZipFile(out, "w") as zout:
        for item in zin.infolist():
            zout.writestr(item, zin.read(item.filename))
        zout.writestr("word/comments.xml", comments_xml)
    return out.getvalue()
