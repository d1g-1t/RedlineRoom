"""Y.Doc schema validation (FR-7, FR-9)."""

from __future__ import annotations

import json
import re
from typing import Any
from uuid import UUID

from pycrdt import Array, Doc, Map, Text

from redline_room.doc.types import SchemaIssue

UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
ALLOWED_ATTRS = frozenset({"ins", "del", "bold", "italic"})
ALLOWED_ROOTS = frozenset({"meta", "clauses"})
CLAUSE_KEYS = frozenset({"id", "heading", "body", "deleted", "suggested"})


def _parse_attr_payload(raw: Any) -> dict[str, Any] | None:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None
    return None


def _check_suggestion_attr(path: str, key: str, value: Any, issues: list[SchemaIssue]) -> None:
    if key in ("bold", "italic"):
        if value is not True and value is not False and value != 1.0 and value != 0.0:
            issues.append(SchemaIssue(path, f"{key} must be boolean", "bad_attr"))
        return
    if key not in ("ins", "del"):
        issues.append(SchemaIssue(path, f"attribute {key!r} not allowed", "bad_attr"))
        return
    payload = _parse_attr_payload(value)
    if payload is None:
        issues.append(SchemaIssue(path, f"{key} value must be JSON object string", "bad_attr"))
        return
    for field in ("id", "author", "party", "at"):
        if field not in payload or not isinstance(payload[field], str):
            issues.append(SchemaIssue(path, f"{key}.{field} must be string", "bad_attr"))
    if "id" in payload and isinstance(payload["id"], str) and not UUID_RE.match(payload["id"]):
        issues.append(SchemaIssue(path, f"{key}.id must be UUID", "bad_attr"))


def _scan_text_attrs(text: Text, path: str, issues: list[SchemaIssue]) -> None:
    for _chunk, attrs in text.diff():
        if not attrs:
            continue
        for k, v in attrs.items():
            if k not in ALLOWED_ATTRS:
                issues.append(SchemaIssue(path, f"attribute {k!r} not allowed", "bad_attr"))
            else:
                _check_suggestion_attr(f"{path}.{k}", k, v, issues)


def validate_schema(doc: Doc) -> list[SchemaIssue]:
    issues: list[SchemaIssue] = []
    roots = set(doc.keys())
    unknown = roots - ALLOWED_ROOTS
    for k in unknown:
        issues.append(SchemaIssue(k, "unexpected root key", "bad_root"))
    if "meta" not in roots:
        issues.append(SchemaIssue("meta", "missing meta map", "missing_meta"))
        return issues
    meta = doc.get("meta", type=Map)
    if not isinstance(meta, Map):
        issues.append(SchemaIssue("meta", "meta must be Map", "bad_type"))
        return issues
    sv = meta.get("schema_version")
    if sv != 1 and sv != 1.0:
        issues.append(SchemaIssue("meta.schema_version", "must be 1", "bad_schema_version"))
    for key in meta.keys():
        if key not in ("schema_version", "room_id", "title"):
            issues.append(SchemaIssue(f"meta.{key}", "unexpected meta key", "bad_meta_key"))

    if "clauses" not in roots:
        issues.append(SchemaIssue("clauses", "missing clauses array", "missing_clauses"))
        return issues
    clauses = doc.get("clauses", type=Array)
    if not isinstance(clauses, Array):
        issues.append(SchemaIssue("clauses", "clauses must be Array", "bad_type"))
        return issues

    for i, item in enumerate(clauses):
        path = f"clauses[{i}]"
        if not isinstance(item, Map):
            issues.append(SchemaIssue(path, "clause must be Map", "bad_type"))
            continue
        keys = set(item.keys())
        for k in keys - CLAUSE_KEYS:
            issues.append(SchemaIssue(f"{path}.{k}", "unexpected clause key", "bad_key"))
        cid = item.get("id")
        if not isinstance(cid, str) or not UUID_RE.match(cid):
            issues.append(SchemaIssue(f"{path}.id", "id must be UUID string", "bad_id"))
            # also try validating via UUID
            try:
                if isinstance(cid, str):
                    UUID(cid)
            except ValueError:
                pass
        heading = item.get("heading")
        body = item.get("body")
        if not isinstance(heading, Text):
            issues.append(SchemaIssue(f"{path}.heading", "must be Text", "bad_type"))
        else:
            _scan_text_attrs(heading, f"{path}.heading", issues)
        if not isinstance(body, Text):
            issues.append(SchemaIssue(f"{path}.body", "must be Text", "bad_type"))
        else:
            _scan_text_attrs(body, f"{path}.body", issues)
        deleted = item.get("deleted")
        if deleted is not None and deleted is not True and deleted is not False:
            issues.append(SchemaIssue(f"{path}.deleted", "must be bool", "bad_type"))
        suggested = item.get("suggested")
        if suggested is not None:
            if not isinstance(suggested, str):
                issues.append(SchemaIssue(f"{path}.suggested", "must be JSON string or null", "bad_type"))
            else:
                try:
                    data = json.loads(suggested)
                except json.JSONDecodeError:
                    issues.append(SchemaIssue(f"{path}.suggested", "invalid JSON", "bad_suggested"))
                else:
                    if not isinstance(data, dict) or data.get("op") not in ("ins", "del"):
                        issues.append(
                            SchemaIssue(f"{path}.suggested", "op must be ins|del", "bad_suggested")
                        )
                    for field in ("id", "author", "party", "at"):
                        if field not in data or not isinstance(data.get(field), str):
                            issues.append(
                                SchemaIssue(
                                    f"{path}.suggested.{field}",
                                    "must be string",
                                    "bad_suggested",
                                )
                            )
    return issues


def ensure_empty_doc(doc: Doc, *, room_id: str, title: str) -> None:
    """Initialize an empty valid FR-7 document."""
    meta = doc.get("meta", type=Map)
    with doc.transaction():
        meta["schema_version"] = 1
        meta["room_id"] = room_id
        meta["title"] = title
        doc.get("clauses", type=Array)
