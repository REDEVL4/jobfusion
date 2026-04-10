from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class MatchJobRequest(BaseModel):
    job_id: str


class MatchResultOut(BaseModel):
    overall_match: float
    required_skill_coverage: float
    preferred_skill_coverage: float
    matched_evidence: list[dict] = Field(default_factory=list)
    gaps: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ResumeTailorRequest(BaseModel):
    profile_id: str
    job_id: str
    document_id: str | None = None
    style: str = "confident"
    target_length: str = "one_page"


class CoverLetterRequest(BaseModel):
    profile_id: str
    job_id: str
    document_id: str | None = None
    tone: str = "concise"


class AsyncTaskOut(BaseModel):
    id: str
    task_type: str
    status: str
    input_json: dict = Field(default_factory=dict)
    output_json: dict | None = None
    error_text: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
