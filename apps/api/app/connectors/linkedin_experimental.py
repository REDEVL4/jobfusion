from __future__ import annotations

from datetime import datetime, timedelta

import httpx

from app.config import settings
from app.connectors.base import CanonicalJob
from app.services.query_planner import QueryPlannerService


class LinkedInExperimentalConnector:
    slug = "linkedin_public_experimental"
    display_name = "LinkedIn Public (Experimental)"

    def __init__(self, *, helper_url: str | None = None, config: dict | None = None) -> None:
        self.helper_url = (helper_url or settings.LINKEDIN_HELPER_URL).rstrip("/")
        self.config = config or {}

    def fetch_jobs(self) -> list[CanonicalJob]:
        default_query = str(self.config.get("default_query") or "data engineer united states")
        planner = QueryPlannerService()
        cleaned_query = planner.clean_query(default_query)
        plan = planner.fallback_plan(cleaned_query)
        payload = {
            "keyword": self._keyword_from_query(cleaned_query),
            "location": str(self.config.get("location") or plan.get("location_scope") or ""),
            "dateSincePosted": str(self.config.get("date_since_posted") or self._date_since_posted(plan)),
            "jobType": str(self.config.get("job_type") or self._job_type(plan)),
            "remoteFilter": str(self.config.get("remote_filter") or self._remote_filter(plan)),
            "salary": str(self.config.get("salary") or ""),
            "experienceLevel": str(self.config.get("experience_level") or self._experience_level(plan)),
            "limit": str(self.config.get("limit") or "10"),
            "page": str(self.config.get("page") or "0"),
            "sortBy": str(self.config.get("sort_by") or "recent"),
            "has_verification": bool(self.config.get("has_verification") or False),
            "under_10_applicants": bool(self.config.get("under_10_applicants") or False),
        }
        response = httpx.post(f"{self.helper_url}/query", json=payload, timeout=90)
        response.raise_for_status()
        items = response.json().get("items", [])
        jobs: list[CanonicalJob] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("position") or "Untitled role").strip()
            url = str(item.get("jobUrl") or "").strip()
            if not url or not title:
                continue
            jobs.append(
                CanonicalJob(
                    external_job_id=url,
                    title=title,
                    company_name=str(item.get("company") or "LinkedIn"),
                    description=str(item.get("salary") or ""),
                    location_text=str(item.get("location") or "Unknown"),
                    remote_type=self._remote_filter(plan) or "unknown",
                    employment_type=self._job_type(plan) or "unknown",
                    experience_level=self._experience_level(plan) or "unknown",
                    source_primary=self.slug,
                    canonical_url=url,
                    apply_url=url,
                    posted_at=self._parse_posted(item.get("date"), item.get("agoTime")),
                    salary_min=None,
                    salary_max=None,
                    salary_currency="USD",
                    skills=[],
                    metadata_json={
                        "confidence_label": "experimental_scraper",
                        "company_logo": item.get("companyLogo"),
                        "ago_time": item.get("agoTime"),
                        "raw_source_item": item,
                    },
                )
            )
        return jobs

    def _keyword_from_query(self, query: str) -> str:
        cleaned = query
        lowered = cleaned.lower()
        replacements = [
            "visa sponsorship",
            "h1b sponsorship",
            "return a structured table with",
            "under 10 applicants",
            "last 24 hours",
            "united states",
            "full time",
            "entry level",
            "mid level",
        ]
        for phrase in replacements:
            lowered = lowered.replace(phrase, " ")
        lowered = lowered.replace("(", " ").replace(")", " ").replace("\"", " ").replace("or", " ")
        tokens = [token for token in lowered.replace(",", " ").split() if len(token) > 2]
        return " ".join(tokens[:8]) or "data engineer"

    def _date_since_posted(self, plan: dict) -> str:
        days = int(plan.get("posted_within_days") or 7)
        if days <= 1:
            return "24hr"
        if days <= 7:
            return "past Week"
        return "past Month"

    def _job_type(self, plan: dict) -> str:
        value = str(plan.get("employment_type") or "").replace("_", " ").strip().lower()
        return value

    def _remote_filter(self, plan: dict) -> str:
        value = str(plan.get("remote_type") or "").strip().lower()
        return value

    def _experience_level(self, plan: dict) -> str:
        value = str(plan.get("experience_band") or "").strip().lower()
        mapping = {
            "entry_to_mid": "entry level",
            "entry": "entry level",
            "mid": "associate",
            "senior": "senior",
        }
        return mapping.get(value, value)

    def _parse_posted(self, date_value: str | None, ago_time: str | None) -> datetime | None:
        if date_value:
            try:
                return datetime.fromisoformat(str(date_value))
            except ValueError:
                pass
        if ago_time:
            lowered = ago_time.lower()
            amount = 0
            parts = lowered.split()
            try:
                amount = int(parts[0])
            except (ValueError, IndexError):
                amount = 0
            if "minute" in lowered:
                return datetime.utcnow() - timedelta(minutes=amount)
            if "hour" in lowered:
                return datetime.utcnow() - timedelta(hours=amount)
            if "day" in lowered:
                return datetime.utcnow() - timedelta(days=amount)
            if "week" in lowered:
                return datetime.utcnow() - timedelta(weeks=amount)
        return None
