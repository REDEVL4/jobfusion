from __future__ import annotations

from datetime import timedelta

from app.connectors.base import CanonicalJob, SourceConnector
from app.utils import utc_now


class DemoConnector(SourceConnector):
    slug = "demo"
    display_name = "Demo Jobs"

    def fetch_jobs(self) -> list[CanonicalJob]:
        now = utc_now()
        return [
            CanonicalJob(
                external_job_id="demo-1",
                title="Senior Python Platform Engineer",
                company_name="Northstar Data",
                description="Build platform services with Python, FastAPI, Postgres, Docker, and AWS. Improve pipelines and developer tooling.",
                location_text="Remote - US",
                remote_type="remote",
                employment_type="full_time",
                experience_level="senior",
                source_primary=self.slug,
                canonical_url="https://example.com/jobs/demo-1",
                apply_url="https://example.com/jobs/demo-1/apply",
                skills=["python", "fastapi", "postgres", "docker", "aws"],
                posted_at=now - timedelta(days=1),
                salary_min=150000,
                salary_max=185000,
                salary_currency="USD",
                metadata_json={"team": "platform"},
            ),
            CanonicalJob(
                external_job_id="demo-2",
                title="Frontend Product Engineer",
                company_name="Meridian Labs",
                description="Ship polished React and Next.js experiences. Collaborate with design and build data-heavy product surfaces.",
                location_text="Chicago, IL",
                remote_type="hybrid",
                employment_type="full_time",
                experience_level="mid",
                source_primary=self.slug,
                canonical_url="https://example.com/jobs/demo-2",
                apply_url="https://example.com/jobs/demo-2/apply",
                skills=["react", "next.js", "typescript", "tailwind"],
                posted_at=now - timedelta(days=2),
                salary_min=120000,
                salary_max=150000,
                salary_currency="USD",
                metadata_json={"team": "product"},
            ),
            CanonicalJob(
                external_job_id="demo-3",
                title="Data Engineer, Analytics",
                company_name="Atlas Health",
                description="Own analytics pipelines, Airflow DAGs, SQL models, and stakeholder-facing data products.",
                location_text="Austin, TX",
                remote_type="onsite",
                employment_type="full_time",
                experience_level="mid",
                source_primary=self.slug,
                canonical_url="https://example.com/jobs/demo-3",
                apply_url="https://example.com/jobs/demo-3/apply",
                skills=["sql", "airflow", "python", "dbt"],
                posted_at=now - timedelta(days=3),
                salary_min=110000,
                salary_max=145000,
                salary_currency="USD",
                metadata_json={"team": "data"},
            ),
        ]

