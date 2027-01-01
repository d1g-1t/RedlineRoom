"""Import JSON template or simple DOCX into Y.Doc (FR-13)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from docx import Document
from pycrdt import Array, Doc, Map, Text
from pydantic import BaseModel, Field

from redline_room.doc.schema import ensure_empty_doc, validate_schema


class ClauseTemplate(BaseModel):
    heading: str
    body: str


class ContractTemplate(BaseModel):
    title: str
    parties: list[dict[str, str]] = Field(default_factory=list)
    clauses: list[ClauseTemplate]


def load_template_json(data: bytes | str) -> ContractTemplate:
    raw = json.loads(data if isinstance(data, str) else data.decode("utf-8"))
    return ContractTemplate.model_validate(raw)


def import_template(doc: Doc, template: ContractTemplate, *, room_id: str) -> list[str]:
    warnings: list[str] = []
    ensure_empty_doc(doc, room_id=room_id, title=template.title)
    clauses = doc.get("clauses", type=Array)
    with doc.transaction():
        meta = doc.get("meta", type=Map)
        meta["title"] = template.title
        for c in template.clauses:
            m = Map()
            clauses.append(m)
            m["id"] = str(uuid.uuid4())
            m["deleted"] = False
            m["suggested"] = None  # type: ignore[assignment]
            h = Text()
            b = Text()
            m["heading"] = h
            m["body"] = b
            h += c.heading
            b += c.body
    issues = validate_schema(doc)
    if issues:
        warnings.append(f"schema issues: {len(issues)}")
    return warnings


def import_docx(doc: Doc, data: bytes, *, room_id: str, title: str = "Imported") -> list[str]:
    warnings: list[str] = []
    document = Document(io_bytes := __import__("io").BytesIO(data))
    ensure_empty_doc(doc, room_id=room_id, title=title)
    clauses = doc.get("clauses", type=Array)
    current: Map | None = None
    with doc.transaction():
        for p in document.paragraphs:
            style = (p.style.name if p.style is not None else "") or ""
            text = p.text.strip()
            if not text:
                continue
            if "Heading" in style:
                m = Map()
                clauses.append(m)
                m["id"] = str(uuid.uuid4())
                m["deleted"] = False
                m["suggested"] = None  # type: ignore[assignment]
                h = Text()
                b = Text()
                m["heading"] = h
                m["body"] = b
                h += text
                current = m
            else:
                if current is None:
                    m = Map()
                    clauses.append(m)
                    m["id"] = str(uuid.uuid4())
                    m["deleted"] = False
                    m["suggested"] = None  # type: ignore[assignment]
                    h = Text()
                    b = Text()
                    m["heading"] = h
                    m["body"] = b
                    h += "Clause"
                    current = m
                body = current.get("body")
                if isinstance(body, Text):
                    if str(body):
                        body += "\n" + text
                    else:
                        body += text
        if document.tables:
            warnings.append("tables ignored")
    return warnings


def document_is_empty(doc: Doc) -> bool:
    clauses = doc.get("clauses", type=Array)
    return len(clauses) == 0
