from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class CandidateProfileUpdate(BaseModel):
    headline: str | None = None
    summary: str | None = None
    target_titles: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    remote_preference: str | None = None
    salary_target_min: float | None = None
    salary_target_max: float | None = None
    style_profile: dict | None = None


class CandidateProfileOut(CandidateProfileUpdate):
    id: str
    user_id: str
    style_profile: dict = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class CandidateFactOut(BaseModel):
    id: str
    fact_type: str
    subject: str | None = None
    organization: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    value_text: str | None = None
    value_json: dict = Field(default_factory=dict)
    confidence: float
    created_at: datetime


class CandidateDocumentOut(BaseModel):
    id: str
    doc_type: str
    filename: str
    label: str | None = None
    mime_type: str
    storage_key: str
    parsed_text: str | None = None
    is_active: bool
    created_at: datetime


class CandidateDocumentUpdate(BaseModel):
    label: str | None = None
    is_active: bool | None = None
