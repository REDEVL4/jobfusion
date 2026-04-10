from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ApplicationCreate(BaseModel):
    job_id: str
    status: str = "saved"
    notes: str | None = None
    reminder_at: datetime | None = None


class ApplicationUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None
    reminder_at: datetime | None = None


class ApplicationEventCreate(BaseModel):
    event_type: str
    payload: dict = Field(default_factory=dict)


class ApplicationDocumentOut(BaseModel):
    id: str
    application_id: str
    doc_type: str
    generation_id: str | None = None
    storage_key: str
    format: str
    version_no: int
    created_at: datetime


class ApplicationOut(BaseModel):
    id: str
    job_id: str
    job_title: str | None = None
    company_name: str | None = None
    status: str
    source_apply_mode: str
    applied_at: datetime | None = None
    reminder_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    documents: list[ApplicationDocumentOut] = Field(default_factory=list)


class ApplicationEventOut(BaseModel):
    id: str
    application_id: str
    event_type: str
    payload: dict = Field(default_factory=dict)
    created_at: datetime
