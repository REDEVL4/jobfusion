from __future__ import annotations

import httpx

from app.connectors.base import CanonicalJob, SourceConnector


class GreenhouseConnector(SourceConnector):
    slug = "greenhouse"
    display_name = "Greenhouse"

    def __init__(self, board_token: str | None = None) -> None:
        self.board_token = board_token

    def fetch_jobs(self) -> list[CanonicalJob]:
        if not self.board_token:
            return []
        url = f"https://boards-api.greenhouse.io/v1/boards/{self.board_token}/jobs"
        response = httpx.get(url, timeout=20)
        response.raise_for_status()
        payload = response.json()
        jobs: list[CanonicalJob] = []
        for item in payload.get("jobs", []):
            jobs.append(
                CanonicalJob(
                    external_job_id=str(item["id"]),
                    title=item.get("title", "Untitled role"),
                    company_name=self.board_token.replace("-", " ").title(),
                    description=item.get("content", ""),
                    location_text=item.get("location", {}).get("name", "Unknown"),
                    remote_type="remote" if "remote" in item.get("title", "").lower() else "unknown",
                    employment_type="full_time",
                    experience_level="unknown",
                    source_primary=self.slug,
                    canonical_url=item.get("absolute_url", ""),
                    apply_url=item.get("absolute_url", ""),
                )
            )
        return jobs

