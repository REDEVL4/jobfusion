from __future__ import annotations

from collections import Counter
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.job import Job, SavedJob
from app.models.user import User
from app.schemas.jobs import JobDetail, JobSearchParams, JobSearchResponse, JobSummary
from app.services.discovery_cache import DiscoveryCacheService
from app.services.ingestion import IngestionService
from app.utils import utc_now


class JobService:
    PARTNER_SOURCES = {"demo", "greenhouse", "lever", "linkedin_talent", "indeed_job_sync", "ashby", "workable", "ziprecruiter_partner"}

    def __init__(self, db: Session) -> None:
        self.db = db

    def search(self, params: JobSearchParams, user: User | None = None) -> JobSearchResponse:
        active_mode = params.mode or IngestionService(self.db).discovery_mode()
        params.mode = active_mode
        if params.mode in {"tavily", "apify"} and not params.q:
            return JobSearchResponse(items=[], total=0, page=params.page, page_size=params.page_size, facets={})
        if params.mode in {"tavily", "apify"} and params.q:
            discovery_prompt = self._compose_discovery_prompt(params)
            cache_payload = {
                "mode": params.mode,
                "q": discovery_prompt,
                "location": params.location,
                "remote_type": params.remote_type,
                "employment_type": params.employment_type,
                "experience_level": params.experience_level,
                "source": params.source,
                "salary_min": params.salary_min,
                "salary_max": params.salary_max,
                "posted_within_days": params.posted_within_days,
                "sort": params.sort,
            }
            cache_key = DiscoveryCacheService().key_for(params.mode, cache_payload)
            try:
                if params.refresh or not DiscoveryCacheService().get(cache_key):
                    IngestionService(self.db).discovery_search(params.mode, discovery_prompt)
                    DiscoveryCacheService().set(
                        cache_key,
                        {"query": discovery_prompt, "mode": params.mode, "cached_at": utc_now().isoformat()},
                    )
            except Exception:
                pass
        query = select(Job).where(Job.status == "active")
        if params.mode == "partner":
            query = query.where(Job.source_primary.in_(self.PARTNER_SOURCES))
        elif params.mode:
            query = query.where(Job.source_primary == params.mode)
        if params.q and params.mode not in {"tavily", "apify"}:
            like = f"%{params.q.lower()}%"
            query = query.where(
                or_(
                    Job.title.ilike(like),
                    Job.company_name.ilike(like),
                    Job.description_clean.ilike(like),
                    Job.location_text.ilike(like),
                )
            )
        if params.remote_type:
            query = query.where(Job.remote_type == params.remote_type)
        if params.employment_type:
            query = query.where(Job.employment_type == params.employment_type)
        if params.experience_level:
            query = query.where(Job.experience_level == params.experience_level)
        if params.source:
            query = query.where(Job.source_primary == params.source)
        jobs = list(self.db.scalars(query.order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())))
        if params.mode in {"tavily", "apify"} and params.q:
            discovery_prompt = self._compose_discovery_prompt(params)
            lowered_prompt = discovery_prompt.strip().lower()
            jobs = [
                job
                for job in jobs
                if self._matches_discovery_prompt((job.metadata_json or {}).get("planning") or {}, lowered_prompt)
            ]
        if params.location:
            location = params.location.lower()
            jobs = [job for job in jobs if location in (job.location_text or "").lower()]
        if params.skills:
            skill_set = {skill.lower() for skill in params.skills}
            jobs = [job for job in jobs if skill_set.intersection({skill.lower() for skill in job.skills})]
        if params.salary_min is not None:
            jobs = [
                job
                for job in jobs
                if job.salary_max is not None and job.salary_max >= params.salary_min
            ]
        if params.salary_max is not None:
            jobs = [
                job
                for job in jobs
                if job.salary_min is not None and job.salary_min <= params.salary_max
            ]
        if params.posted_within_days is not None:
            cutoff = utc_now() - timedelta(days=params.posted_within_days)
            jobs = [job for job in jobs if job.posted_at and job.posted_at >= cutoff]
        jobs = self._sort_jobs(jobs, params)
        total = len(jobs)
        start = (params.page - 1) * params.page_size
        page_jobs = jobs[start : start + params.page_size]
        saved_ids = self._saved_job_ids(user) if user else set()
        items = [self._to_summary(job, saved=job.id in saved_ids) for job in page_jobs]
        facets = {
            "remote_type": dict(Counter(job.remote_type or "unknown" for job in jobs)),
            "employment_type": dict(Counter(job.employment_type or "unknown" for job in jobs)),
            "experience_level": dict(Counter(job.experience_level or "unknown" for job in jobs)),
            "source_primary": dict(Counter(job.source_primary or "unknown" for job in jobs)),
        }
        return JobSearchResponse(items=items, total=total, page=params.page, page_size=params.page_size, facets=facets)

    def get_job(self, job_id: str, user: User | None = None) -> JobDetail | None:
        job = self.db.get(Job, job_id)
        if not job:
            return None
        saved_ids = self._saved_job_ids(user) if user else set()
        summary = self._to_summary(job, saved=job.id in saved_ids)
        return JobDetail(
            **summary.model_dump(),
            description_raw=job.description_raw,
            description_clean=job.description_clean,
            metadata_json=job.metadata_json,
        )

    def similar_jobs(self, job_id: str, user: User | None = None) -> list[JobSummary]:
        job = self.db.get(Job, job_id)
        if not job:
            return []
        jobs = list(self.db.scalars(select(Job).where(Job.id != job_id, Job.status == "active").order_by(Job.posted_at.desc().nullslast())))
        ranked = sorted(
            jobs,
            key=lambda candidate: len(set(skill.lower() for skill in candidate.skills) & set(skill.lower() for skill in job.skills)),
            reverse=True,
        )
        saved_ids = self._saved_job_ids(user) if user else set()
        return [self._to_summary(candidate, saved=candidate.id in saved_ids) for candidate in ranked[:4]]

    def save_job(self, user_id: str, job_id: str) -> None:
        if not self.db.get(Job, job_id):
            raise ValueError("Job not found")
        existing = self.db.get(SavedJob, {"user_id": user_id, "job_id": job_id})
        if not existing:
            self.db.add(SavedJob(user_id=user_id, job_id=job_id))
            self.db.commit()

    def unsave_job(self, user_id: str, job_id: str) -> None:
        saved = self.db.get(SavedJob, {"user_id": user_id, "job_id": job_id})
        if saved:
            self.db.delete(saved)
            self.db.commit()

    def saved_jobs(self, user: User) -> list[JobSummary]:
        saved = list(self.db.scalars(select(SavedJob).where(SavedJob.user_id == user.id)))
        jobs = [self.db.get(Job, item.job_id) for item in saved]
        return [self._to_summary(job, saved=True) for job in jobs if job]

    def _saved_job_ids(self, user: User | None) -> set[str]:
        if not user:
            return set()
        saved = list(self.db.scalars(select(SavedJob).where(SavedJob.user_id == user.id)))
        return {item.job_id for item in saved}

    def _sort_jobs(self, jobs: list[Job], params: JobSearchParams) -> list[Job]:
        if params.sort == "salary":
            return sorted(jobs, key=lambda job: (job.salary_max or 0, job.posted_at or job.created_at), reverse=True)
        if params.sort == "recency" or not params.q:
            return sorted(jobs, key=lambda job: (job.posted_at or job.created_at, job.created_at), reverse=True)

        lowered_query = params.q.lower()

        def relevance(job: Job) -> tuple[int, object, object]:
            score = 0
            if lowered_query in job.title.lower():
                score += 6
            if lowered_query in job.company_name.lower():
                score += 4
            if lowered_query in (job.location_text or "").lower():
                score += 2
            score += sum(1 for skill in job.skills if lowered_query in skill.lower()) * 3
            score += sum(1 for token in lowered_query.split() if token and token in (job.description_clean or job.description_raw or "").lower())
            return (score, job.posted_at or job.created_at, job.created_at)

        return sorted(jobs, key=relevance, reverse=True)

    def _compose_discovery_prompt(self, params: JobSearchParams) -> str:
        if params.mode not in {"tavily", "apify"}:
            return params.q or ""

        query = (params.q or "").strip()
        if any(marker in query.lower() for marker in ["use apify", "use tavily", "return a structured table", "under 10 applicants", "visa sponsorship", "h1b"]):
            return query

        clauses = [query] if query else []
        if params.location:
            clauses.append(f"in {params.location}")
        if params.remote_type and params.remote_type != "all":
            clauses.append(f"{params.remote_type} work")
        if params.employment_type and params.employment_type != "all":
            clauses.append(f"{params.employment_type.replace('_', ' ')} roles")
        if params.experience_level and params.experience_level != "all":
            clauses.append(f"{params.experience_level} level")
        if params.posted_within_days:
            clauses.append(f"posted within the last {params.posted_within_days} days")
        if params.salary_min:
            clauses.append(f"salary at least {int(params.salary_min)} USD")
        if params.salary_max:
            clauses.append(f"salary up to {int(params.salary_max)} USD")
        if params.source and params.source != "all":
            clauses.append(f"prefer source {params.source}")
        return ", ".join(clauses)

    def _to_summary(self, job: Job, *, saved: bool) -> JobSummary:
        return JobSummary(
            id=job.id,
            title=job.title,
            company_name=job.company_name,
            location_text=job.location_text,
            remote_type=job.remote_type,
            employment_type=job.employment_type,
            experience_level=job.experience_level,
            salary_min=job.salary_min,
            salary_max=job.salary_max,
            salary_currency=job.salary_currency,
            source_primary=job.source_primary,
            status=job.status,
            posted_at=job.posted_at,
            canonical_url=job.canonical_url,
            apply_url=job.apply_url,
            skills=job.skills,
            applicant_count=self._applicant_count(job),
            confidence_label=self._confidence_label(job),
            saved=saved,
        )

    def _applicant_count(self, job: Job) -> int | None:
        metadata = job.metadata_json or {}
        try:
            value = metadata.get("applicant_count")
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    def _confidence_label(self, job: Job) -> str:
        metadata = job.metadata_json or {}
        if metadata.get("confidence_label"):
            return str(metadata["confidence_label"])
        if job.source_primary in {"greenhouse", "lever", "linkedin_talent", "indeed_job_sync", "ashby", "workable", "ziprecruiter_partner"}:
            return "official_feed"
        if job.source_primary == "apify":
            return "scraper_derived"
        if job.source_primary == "tavily":
            return "web_discovered"
        if job.source_primary == "linkedin_public_experimental":
            return "experimental_linkedin"
        if job.source_primary == "demo":
            return "demo"
        return "partner_scaffold"

    def _matches_discovery_prompt(self, planning: dict, lowered_prompt: str) -> bool:
        candidates = [
            planning.get("query"),
            planning.get("clean_query"),
            planning.get("search_query"),
            *(planning.get("search_queries") or []),
        ]
        return any(str(item).strip().lower() == lowered_prompt for item in candidates if item)
