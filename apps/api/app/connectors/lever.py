from __future__ import annotations

import httpx

from app.connectors.base import CanonicalJob, SourceConnector


class LeverConnector(SourceConnector):
    slug = "lever"
    display_name = "Lever"

    def __init__(self, company_slug: str | None = None) -> None:
        self.company_slug = company_slug

    def fetch_jobs(self) -> list[CanonicalJob]:
        if not self.company_slug:
            return []
        url = f"https://api.lever.co/v0/postings/{self.company_slug}?mode=json"
        response = httpx.get(url, timeout=20)
        response.raise_for_status()
        payload = response.json()
        jobs: list[CanonicalJob] = []
        for item in payload:
            jobs.append(
                CanonicalJob(
                    external_job_id=item.get("id", ""),
                    title=item.get("text", "Untitled role"),
                    company_name=self.company_slug.replace("-", " ").title(),
                    description=item.get("descriptionPlain", ""),
                    location_text=item.get("categories", {}).get("location", "Unknown"),
                    remote_type="remote" if "remote" in item.get("descriptionPlain", "").lower() else "unknown",
                    employment_type=item.get("categories", {}).get("commitment", "full_time").lower().replace(" ", "_"),
                    experience_level=item.get("categories", {}).get("team", "unknown"),
                    source_primary=self.slug,
                    canonical_url=item.get("hostedUrl", ""),
                    apply_url=item.get("applyUrl", item.get("hostedUrl", "")),
                )
            )
        return jobs

