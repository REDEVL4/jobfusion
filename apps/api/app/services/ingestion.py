from __future__ import annotations

import re
from sqlalchemy import delete
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.connectors.apify import ApifyConnector
from app.connectors.base import CanonicalJob, SourceConnector
from app.connectors.demo import DemoConnector
from app.connectors.greenhouse import GreenhouseConnector
from app.connectors.lever import LeverConnector
from app.connectors.linkedin_experimental import LinkedInExperimentalConnector
from app.connectors.tavily import TavilyConnector
from app.models.job import IngestionRun, Job, JobSource, JobSourceMapping, RawJobEvent
from app.services.query_planner import QueryPlannerService
from app.utils import sha256_text, utc_now


class IngestionService:
    SECRET_PATTERN = re.compile(r"(?P<name>token|api_key)=[^'\s&]+", re.IGNORECASE)
    CONNECTOR_TEMPLATES = {
        "demo": {
            "display_name": "Demo Jobs",
            "connector_type": "demo",
            "mode": "local_seed",
            "docs_url": None,
            "config_json": {},
            "config_fields": [],
        },
        "greenhouse": {
            "display_name": "Greenhouse",
            "connector_type": "api",
            "mode": "approved_public_feed",
            "docs_url": "https://developers.greenhouse.io/job-board.html",
            "config_json": {"board_token": None},
            "config_fields": [{"key": "board_token", "label": "Board token", "required": True, "secret": False}],
        },
        "lever": {
            "display_name": "Lever",
            "connector_type": "api",
            "mode": "approved_public_feed",
            "docs_url": "https://github.com/lever/postings-api",
            "config_json": {"company_slug": None},
            "config_fields": [{"key": "company_slug", "label": "Company slug", "required": True, "secret": False}],
        },
        "ashby": {
            "display_name": "Ashby",
            "connector_type": "partner_api",
            "mode": "partner_scaffold",
            "docs_url": "https://developers.ashbyhq.com/",
            "config_json": {"api_key": None, "organization_slug": None},
            "config_fields": [
                {"key": "organization_slug", "label": "Organization slug", "required": True, "secret": False},
                {"key": "api_key", "label": "API key", "required": True, "secret": True},
            ],
        },
        "workable": {
            "display_name": "Workable",
            "connector_type": "partner_api",
            "mode": "partner_scaffold",
            "docs_url": "https://workable.readme.io/reference/jobs",
            "config_json": {"subdomain": None, "api_key": None},
            "config_fields": [
                {"key": "subdomain", "label": "Subdomain", "required": True, "secret": False},
                {"key": "api_key", "label": "API key", "required": True, "secret": True},
            ],
        },
        "linkedin_talent": {
            "display_name": "LinkedIn Talent",
            "connector_type": "partner_api",
            "mode": "partner_scaffold",
            "docs_url": "https://learn.microsoft.com/en-us/linkedin/talent/",
            "config_json": {"client_id": None, "client_secret": None, "organization_id": None},
            "config_fields": [
                {"key": "organization_id", "label": "Organization ID", "required": True, "secret": False},
                {"key": "client_id", "label": "Client ID", "required": True, "secret": False},
                {"key": "client_secret", "label": "Client secret", "required": True, "secret": True},
            ],
        },
        "linkedin_public_experimental": {
            "display_name": "LinkedIn Public (Experimental)",
            "connector_type": "experimental_node",
            "mode": "experimental_node",
            "docs_url": "https://github.com/VishwaGauravIn/linkedin-jobs-api",
            "config_json": {
                "default_query": "data engineer united states",
                "location": "United States",
                "date_since_posted": "past Week",
                "job_type": "full time",
                "remote_filter": "",
                "salary": "",
                "experience_level": "entry level",
                "limit": "10",
                "page": "0",
                "sort_by": "recent",
                "has_verification": False,
                "under_10_applicants": False,
            },
            "config_fields": [
                {"key": "default_query", "label": "Default sync query", "required": False, "secret": False},
                {"key": "location", "label": "Location", "required": False, "secret": False},
                {"key": "date_since_posted", "label": "Date since posted", "required": False, "secret": False},
                {"key": "job_type", "label": "Job type", "required": False, "secret": False},
                {"key": "remote_filter", "label": "Remote filter", "required": False, "secret": False},
                {"key": "salary", "label": "Minimum salary", "required": False, "secret": False},
                {"key": "experience_level", "label": "Experience level", "required": False, "secret": False},
                {"key": "limit", "label": "Limit", "required": False, "secret": False},
                {"key": "page", "label": "Page", "required": False, "secret": False},
                {"key": "sort_by", "label": "Sort by", "required": False, "secret": False},
                {"key": "has_verification", "label": "Verified company only", "required": False, "secret": False},
                {"key": "under_10_applicants", "label": "Under 10 applicants", "required": False, "secret": False},
            ],
        },
        "indeed_job_sync": {
            "display_name": "Indeed Job Sync",
            "connector_type": "partner_api",
            "mode": "partner_scaffold",
            "docs_url": "https://docs.indeed.com/job-sync-api/",
            "config_json": {"publisher_id": None, "api_key": None},
            "config_fields": [
                {"key": "publisher_id", "label": "Publisher ID", "required": True, "secret": False},
                {"key": "api_key", "label": "API key", "required": True, "secret": True},
            ],
        },
        "ziprecruiter_partner": {
            "display_name": "ZipRecruiter Partner",
            "connector_type": "partner_api",
            "mode": "partner_scaffold",
            "docs_url": "https://www.ziprecruiter.com/publishers",
            "config_json": {"api_key": None},
            "config_fields": [{"key": "api_key", "label": "API key", "required": True, "secret": True}],
        },
        "tavily": {
            "display_name": "Tavily Discovery",
            "connector_type": "research_api",
            "mode": "tavily",
            "docs_url": "https://docs.tavily.com/documentation/api-reference/introduction",
            "config_json": {"api_key": None, "max_results": 10, "default_query": "data engineer visa sponsorship last 24 hours united states", "include_domains_csv": "linkedin.com,indeed.com,glassdoor.com,careerbuilder.com,wellfound.com,roberthalf.com,ziprecruiter.com"},
            "config_fields": [
                {"key": "api_key", "label": "API key", "required": True, "secret": True},
                {"key": "max_results", "label": "Max results", "required": False, "secret": False},
                {"key": "default_query", "label": "Default sync query", "required": False, "secret": False},
                {"key": "include_domains_csv", "label": "Domains CSV", "required": False, "secret": False},
            ],
        },
        "apify": {
            "display_name": "Apify Discovery",
            "connector_type": "research_api",
            "mode": "apify",
            "docs_url": "https://docs.apify.com/api/v2",
            "config_json": {"api_token": None, "actor_id": "apify/rag-web-browser", "max_results": 8, "default_query": "data engineer visa sponsorship last 24 hours united states", "input_template_json": None},
            "config_fields": [
                {"key": "api_token", "label": "API token", "required": True, "secret": True},
                {"key": "actor_id", "label": "Actor ID", "required": False, "secret": False},
                {"key": "max_results", "label": "Max results", "required": False, "secret": False},
                {"key": "default_query", "label": "Default sync query", "required": False, "secret": False},
                {"key": "input_template_json", "label": "Input template JSON", "required": False, "secret": False},
            ],
        },
        "discovery_control": {
            "display_name": "Discovery Control",
            "connector_type": "system",
            "mode": "control",
            "docs_url": None,
            "config_json": {"mode": "partner", "planner_provider": "ollama", "planner_model": settings.OLLAMA_MODEL},
            "config_fields": [
                {"key": "mode", "label": "Mode", "required": True, "secret": False},
                {"key": "planner_provider", "label": "Planner provider", "required": False, "secret": False},
                {"key": "planner_model", "label": "Planner model", "required": False, "secret": False},
            ],
        },
    }

    def __init__(self, db: Session) -> None:
        self.db = db

    def ensure_sources(self) -> None:
        for slug, metadata in self.CONNECTOR_TEMPLATES.items():
            source = self.db.scalar(select(JobSource).where(JobSource.slug == slug))
            if not source:
                self.db.add(
                    JobSource(
                        slug=slug,
                        display_name=metadata["display_name"],
                        connector_type=metadata["connector_type"],
                        config_json=metadata["config_json"],
                    )
                )
                continue

            existing_config = source.config_json or {}
            template_config = metadata.get("config_json") or {}
            merged_config = dict(template_config)
            for key, value in existing_config.items():
                if value is None:
                    continue
                if isinstance(value, str) and not value.strip():
                    continue
                merged_config[key] = value
            changed = False
            if source.connector_type != metadata["connector_type"]:
                source.connector_type = metadata["connector_type"]
                changed = True
            if merged_config != existing_config:
                source.config_json = merged_config
                changed = True
            if changed:
                self.db.add(source)
        self.db.commit()

    def connector_for_source(self, source: JobSource) -> SourceConnector:
        if source.slug == "demo":
            return DemoConnector()
        if source.slug == "greenhouse":
            return GreenhouseConnector(board_token=source.config_json.get("board_token"))
        if source.slug == "lever":
            return LeverConnector(company_slug=source.config_json.get("company_slug"))
        if source.slug == "linkedin_public_experimental":
            return LinkedInExperimentalConnector(config=source.config_json)
        raise ValueError(f"Unsupported source: {source.slug}")

    def ingest_source(self, source_slug: str) -> IngestionRun:
        source = self.db.scalar(select(JobSource).where(JobSource.slug == source_slug))
        if not source:
            raise ValueError("Unknown source")

        if source.slug != "demo" and not settings.ENABLE_REMOTE_CONNECTORS:
            raise ValueError("Remote connectors are disabled")
        if source.slug not in {"demo", "greenhouse", "lever", "linkedin_public_experimental"}:
            if source.slug not in {"tavily", "apify"}:
                raise ValueError("This connector is scaffolded for credentials and docs, but live sync is not implemented yet")

        run = IngestionRun(source_id=source.id, status="running")
        self.db.add(run)
        self.db.commit()
        try:
            if source.slug in {"tavily", "apify"}:
                query = source.config_json.get("default_query") or "software engineer remote united states"
                jobs = self.discovery_search(source.slug, query)
                run.fetched_count = len(jobs)
                run.upserted_count = len(jobs)
            else:
                connector = self.connector_for_source(source)
                jobs = connector.fetch_jobs()
                run.fetched_count = len(jobs)
                for item in jobs:
                    self._upsert_job(source=source, job=item)
                run.upserted_count = len(jobs)

            run.status = "completed"
            run.completed_at = utc_now()
            source.last_synced_at = utc_now()
            self.db.add(run)
            self.db.add(source)
            self.db.commit()
            self.db.refresh(run)
            return run
        except Exception as exc:
            run.status = "failed"
            run.error_count = 1
            run.message = self._sanitize_error_message(str(exc))
            run.completed_at = utc_now()
            self.db.add(run)
            self.db.commit()
            raise

    def _upsert_job(self, *, source: JobSource, job: CanonicalJob) -> Job:
        fingerprint = sha256_text("|".join([job.source_primary, job.external_job_id, job.title, job.company_name]))
        stored = self.db.scalar(select(Job).where(Job.canonical_fingerprint == fingerprint))
        if not stored:
            stored = Job(canonical_fingerprint=fingerprint)
            self.db.add(stored)
        stored.company_name = job.company_name
        stored.title = job.title
        stored.description_raw = job.description
        stored.description_clean = job.description
        stored.location_text = job.location_text
        stored.remote_type = job.remote_type
        stored.employment_type = job.employment_type
        stored.experience_level = job.experience_level
        stored.skills = job.skills
        stored.source_primary = job.source_primary
        stored.external_job_id = job.external_job_id
        stored.canonical_url = job.canonical_url
        stored.apply_url = job.apply_url
        stored.apply_type = "external"
        stored.status = "active"
        stored.posted_at = job.posted_at
        stored.salary_min = job.salary_min
        stored.salary_max = job.salary_max
        stored.salary_currency = job.salary_currency
        stored.metadata_json = job.metadata_json
        self.db.commit()
        self.db.refresh(stored)

        mapping = self.db.scalar(select(JobSourceMapping).where(JobSourceMapping.job_id == stored.id, JobSourceMapping.source_id == source.id))
        if not mapping:
            mapping = JobSourceMapping(job_id=stored.id, source_id=source.id, external_job_id=job.external_job_id, source_url=job.canonical_url)
            self.db.add(mapping)
        mapping.raw_payload_hash = fingerprint
        self.db.add(RawJobEvent(source_id=source.id, event_type="upsert", external_job_id=job.external_job_id, payload=job.metadata_json))
        self.db.commit()
        return stored

    def connector_metadata(self, slug: str) -> dict:
        return self.CONNECTOR_TEMPLATES.get(slug, {})

    def discovery_mode(self) -> str:
        source = self.db.scalar(select(JobSource).where(JobSource.slug == "discovery_control"))
        return str(source.config_json.get("mode", "partner")) if source else "partner"

    def planner_settings(self) -> tuple[str, str | None]:
        source = self.db.scalar(select(JobSource).where(JobSource.slug == "discovery_control"))
        if not source:
            return QueryPlannerService().provider_for_planning()
        config = source.config_json or {}
        return str(config.get("planner_provider") or "ollama"), config.get("planner_model")

    def discovery_search(self, mode: str, query: str) -> list[Job]:
        source = self.db.scalar(select(JobSource).where(JobSource.slug == mode))
        if not source:
            raise ValueError("Discovery connector not found")
        planner_provider, planner_model = self.planner_settings()
        plan = QueryPlannerService().plan(query, provider=planner_provider, model=planner_model)
        if mode == "tavily":
            connector = TavilyConnector(
                api_key=source.config_json.get("api_key"),
                max_results=int(source.config_json.get("max_results") or 10),
                include_domains=[item.strip() for item in str(source.config_json.get("include_domains_csv") or "").split(",") if item.strip()],
            )
            jobs = connector.search_jobs(plan, llm_provider=planner_provider, llm_model=planner_model)
        elif mode == "apify":
            connector = ApifyConnector(
                api_token=source.config_json.get("api_token"),
                actor_id=source.config_json.get("actor_id"),
                input_template_json=source.config_json.get("input_template_json"),
                max_results=int(source.config_json.get("max_results") or 8),
            )
            jobs = connector.search_jobs(plan, llm_provider=planner_provider, llm_model=planner_model)
        else:
            raise ValueError("Unsupported discovery mode")

        self._deactivate_discovery_results(mode=mode, query=query)
        persisted: list[Job] = []
        for item in jobs:
            item.metadata_json["planning"] = {
                "planner_provider": plan.get("planner_provider"),
                "planner_model": plan.get("planner_model"),
                "query": query,
                "clean_query": plan.get("clean_query"),
                "search_query": plan.get("search_query"),
                "search_queries": plan.get("search_queries") or [],
                "query_summary": plan.get("query_summary"),
            }
            persisted.append(self._upsert_job(source=source, job=item))
        return persisted

    def _deactivate_discovery_results(self, *, mode: str, query: str) -> None:
        jobs = list(self.db.scalars(select(Job).where(Job.source_primary == mode, Job.status == "active")))
        for job in jobs:
            planning = (job.metadata_json or {}).get("planning") or {}
            if planning.get("query") == query:
                job.status = "inactive"
                self.db.add(job)
                self.db.execute(delete(JobSourceMapping).where(JobSourceMapping.job_id == job.id))
        self.db.commit()

    def _sanitize_error_message(self, message: str) -> str:
        return self.SECRET_PATTERN.sub(lambda match: f"{match.group('name')}=<redacted>", message)
