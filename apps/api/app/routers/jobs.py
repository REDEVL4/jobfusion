from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.schemas.jobs import JobSearchParams, JobSearchResponse, JobSummary
from app.services.jobs import JobService

router = APIRouter(prefix="/v1/jobs", tags=["jobs"])


@router.get("/search", response_model=JobSearchResponse)
def search_jobs(
    q: str | None = Query(default=None),
    mode: str | None = Query(default=None),
    refresh: bool = Query(default=False),
    remote_type: str | None = Query(default=None),
    employment_type: str | None = Query(default=None),
    experience_level: str | None = Query(default=None),
    location: str | None = Query(default=None),
    source: str | None = Query(default=None),
    salary_min: float | None = Query(default=None),
    salary_max: float | None = Query(default=None),
    posted_within_days: int | None = Query(default=None, ge=1, le=90),
    sort: str = Query(default="relevance"),
    skills: list[str] = Query(default=[]),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    params = JobSearchParams(
        q=q,
        mode=mode,
        refresh=refresh,
        remote_type=remote_type,
        employment_type=employment_type,
        experience_level=experience_level,
        location=location,
        source=source,
        salary_min=salary_min,
        salary_max=salary_max,
        posted_within_days=posted_within_days,
        skills=skills,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return JobService(db).search(params)


@router.get("/saved", response_model=list[JobSummary])
def saved_jobs(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return JobService(db).saved_jobs(current_user)


@router.get("/{job_id}")
def get_job(job_id: str, db: Session = Depends(get_db)):
    detail = JobService(db).get_job(job_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Job not found")
    return detail


@router.get("/{job_id}/similar", response_model=list[JobSummary])
def similar_jobs(job_id: str, db: Session = Depends(get_db)):
    return JobService(db).similar_jobs(job_id)


@router.post("/{job_id}/save", status_code=status.HTTP_204_NO_CONTENT)
def save_job(job_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        JobService(db).save_job(current_user.id, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None


@router.delete("/{job_id}/save", status_code=status.HTTP_204_NO_CONTENT)
def unsave_job(job_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    JobService(db).unsave_job(current_user.id, job_id)
    return None
