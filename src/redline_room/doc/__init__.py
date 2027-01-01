"""Document core — pure functions (TZ § 7.5)."""

from redline_room.doc.schema import ensure_empty_doc, validate_schema
from redline_room.doc.suggestions import resolve_batch, resolve_suggestion
from redline_room.doc.types import ClauseView, GuardResult, SchemaIssue, Suggestion
from redline_room.doc.views import (
    accepted_view,
    canonical_bytes,
    content_sha256,
    list_suggestions,
    proposed_view,
)

__all__ = [
    "ClauseView",
    "GuardResult",
    "SchemaIssue",
    "Suggestion",
    "accepted_view",
    "canonical_bytes",
    "content_sha256",
    "ensure_empty_doc",
    "list_suggestions",
    "proposed_view",
    "resolve_batch",
    "resolve_suggestion",
    "validate_schema",
]
