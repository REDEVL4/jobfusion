from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class JobSearchParams(BaseModel):
    q: str | None = None
    mode: str | None = None
    refresh: bool = False
    remote_type: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    location: str | None = None
    source: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    posted_within_days: int | None = None
    skills: list[str] = Field(default_factory=list)
    sort: str = "relevance"
    page: int = 1
    page_size: int = 12


class JobSummary(BaseModel):
    id: str
    title: str
    company_name: str
    location_text: str | None = None
    remote_type: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    source_primary: str
    status: str
    posted_at: datetime | None = None
    canonical_url: str | None = None
    apply_url: str | None = None
    skills: list[str] = Field(default_factory=list)
    applicant_count: int | None = None
    match_score: float | None = None
    confidence_label: str | None = None
    saved: bool = False


class JobDetail(JobSummary):
    description_raw: str | None = None
    description_clean: str | None = None
    metadata_json: dict = Field(default_factory=dict)


class JobSearchResponse(BaseModel):
    items: list[JobSummary]
    total: int
    page: int
    page_size: int
    facets: dict = Field(default_factory=dict)
