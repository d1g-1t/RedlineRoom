"""Shared document view types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True, slots=True)
class ClauseView:
    id: str
    number: int
    heading: str
    body: str
    deleted: bool = False


@dataclass(frozen=True, slots=True)
class Suggestion:
    id: str
    op: Literal["ins", "del"]
    author: str
    party: str
    at: str
    clause_id: str
    field: Literal["heading", "body", "structure"] = "body"
    text: str = ""
    start: int | None = None
    end: int | None = None


@dataclass(frozen=True, slots=True)
class SchemaIssue:
    path: str
    message: str
    code: str = "schema_violation"


@dataclass(frozen=True, slots=True)
class GuardResult:
    ok: bool
    reason: str | None = None
    hint: str | None = None
    event: str | None = None  # e.g. suggestion_resolved
    meta: dict[str, Any] = field(default_factory=dict)
