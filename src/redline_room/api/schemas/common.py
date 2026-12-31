from __future__ import annotations
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field
from redline_room.legal.notices import FR36_NOTICE

class PartyIn(BaseModel):
    code: str = Field(pattern=r"^[a-z][a-z0-9_]{1,31}$")
    name: str = Field(max_length=200)

class RoomCreate(BaseModel):
    title: str = Field(max_length=300)
    parties: list[PartyIn]
    my_party: str
    template_id: str | None = None

class PartyOut(BaseModel):
    code: str
    name: str

class MembershipOut(BaseModel):
    id: UUID
    user_id: UUID
    party: str
    role: str
    can_approve: bool
    display_name: str | None = None

class ApprovalStatusOut(BaseModel):
    agreed_version: int | None = None
    current_matches_agreed: bool = False

class RoomOut(BaseModel):
    id: UUID
    title: str
    status: str
    parties: list[PartyOut]
    approval_status: ApprovalStatusOut | None = None

class InvitationCreate(BaseModel):
    party_code: str
    role: str
    can_approve: bool = False
    expires_in: int = Field(default=86400, le=604800)

class InvitationOut(BaseModel):
    token: str
    url: str
    expires_at: datetime

class MemberPatch(BaseModel):
    role: str | None = None
    can_approve: bool | None = None

class TicketCreate(BaseModel):
    purpose: str = Field(pattern=r"^(sync|events)$")

class TicketOut(BaseModel):
    ticket: str
    expires_at: datetime
    url: str

class ClauseOut(BaseModel):
    id: str
    number: int
    heading: str
    body: str

class DocumentOut(BaseModel):
    clauses: list[ClauseOut]

class SuggestionOut(BaseModel):
    id: str
    op: str
    author: str
    party: str
    at: str
    clause_id: str
    text: str = ""

class BatchSuggestions(BaseModel):
    action: str
    ids: list[str] | None = None
    author: str | None = None
    party: str | None = None

class VersionCreate(BaseModel):
    label: str = Field(max_length=200)
    note: str | None = None

class ApprovalIn(BaseModel):
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

class ApprovalOut(BaseModel):
    party: str
    member: str
    approved_at: datetime
    revoked_at: datetime | None = None

class VersionOut(BaseModel):
    number: int
    label: str
    note: str | None
    content_sha256: str
    pending_suggestions: int
    approvable: bool
    created_by: str
    created_at: datetime
    approvals: list[ApprovalOut] = []
    notice: str = FR36_NOTICE

class CommentCreate(BaseModel):
    clause_id: UUID
    start: int
    end: int
    body: str
    visibility: str = Field(pattern=r"^(shared|internal)$")
    thread_id: UUID | None = None
    field: str = "body"

class CommentOut(BaseModel):
    id: UUID
    clause_id: UUID
    body: str
    visibility: str
    party: str
    author: str
    quote: str
    anchor_state: str
    current_range: list[int] | None = None
    thread_id: UUID | None = None
    resolved_at: datetime | None = None

class DevTokenIn(BaseModel):
    email: str
    display_name: str | None = None
