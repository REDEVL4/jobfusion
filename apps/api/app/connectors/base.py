from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class CanonicalJob:
    external_job_id: str
    title: str
    company_name: str
    description: str
    location_text: str
    remote_type: str
    employment_type: str
    experience_level: str
    source_primary: str
    canonical_url: str
    apply_url: str
    skills: list[str] = field(default_factory=list)
    posted_at: datetime | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    metadata_json: dict = field(default_factory=dict)


class SourceConnector:
    slug: str = "base"
    display_name: str = "Base Connector"

    def fetch_jobs(self) -> list[CanonicalJob]:
        raise NotImplementedError

