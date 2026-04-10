from __future__ import annotations

from sqlalchemy import func
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.job import IngestionRun, Job, JobSource
from app.services.ingestion import IngestionService

router = APIRouter(prefix="/v1/admin", tags=["admin"])


@router.post("/seed-demo-jobs")
def seed_demo_jobs(db: Session = Depends(get_db)):
    try:
        run = IngestionService(db).ingest_source("demo")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"run_id": run.id, "status": run.status, "upserted_count": run.upserted_count}


@router.get("/connectors/status")
def connector_status(db: Session = Depends(get_db)):
    ingestion = IngestionService(db)
    ingestion.ensure_sources()
    sources = list(db.scalars(select(JobSource).order_by(JobSource.display_name)))
    job_counts = dict(
        db.execute(select(Job.source_primary, func.count(Job.id)).group_by(Job.source_primary)).all()
    )
    last_runs: dict[str, IngestionRun] = {}
    for run in db.scalars(select(IngestionRun).order_by(IngestionRun.started_at.desc())):
        if run.source_id and run.source_id not in last_runs:
            last_runs[run.source_id] = run
    return [
        {
            "id": source.id,
            "slug": source.slug,
            "display_name": source.display_name,
            "is_enabled": source.is_enabled,
            "last_synced_at": source.last_synced_at,
            "config_json": source.config_json,
            "connector_type": source.connector_type,
            "mode": ingestion.connector_metadata(source.slug).get("mode"),
            "docs_url": ingestion.connector_metadata(source.slug).get("docs_url"),
            "config_fields": ingestion.connector_metadata(source.slug).get("config_fields", []),
            "job_count": job_counts.get(source.slug, 0),
            "last_run": (
                {
                    "id": last_runs[source.id].id,
                    "status": last_runs[source.id].status,
                    "started_at": last_runs[source.id].started_at,
                    "completed_at": last_runs[source.id].completed_at,
                    "upserted_count": last_runs[source.id].upserted_count,
                }
                if source.id in last_runs
                else None
            ),
        }
        for source in sources
    ]


@router.patch("/connectors/{source_slug}")
def update_connector(source_slug: str, payload: dict, db: Session = Depends(get_db)):
    ingestion = IngestionService(db)
    ingestion.ensure_sources()
    source = db.scalar(select(JobSource).where(JobSource.slug == source_slug))
    if not source:
        raise HTTPException(status_code=404, detail="Connector not found")
    if "display_name" in payload:
        source.display_name = payload["display_name"]
    if "is_enabled" in payload:
        source.is_enabled = bool(payload["is_enabled"])
    if "config_json" in payload and isinstance(payload["config_json"], dict):
        source.config_json = {
            **(source.config_json or {}),
            **payload["config_json"],
        }
    db.commit()
    db.refresh(source)
    return {
        "id": source.id,
        "slug": source.slug,
        "display_name": source.display_name,
        "is_enabled": source.is_enabled,
        "config_json": source.config_json,
    }


@router.post("/connectors/{source_slug}/sync")
def sync_connector(source_slug: str, db: Session = Depends(get_db)):
    try:
        run = IngestionService(db).ingest_source(source_slug)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "run_id": run.id,
        "source_id": run.source_id,
        "status": run.status,
        "fetched_count": run.fetched_count,
        "upserted_count": run.upserted_count,
        "completed_at": run.completed_at,
    }


@router.get("/ingestion/runs")
def list_ingestion_runs(limit: int = 20, db: Session = Depends(get_db)):
    runs = list(
        db.scalars(
            select(IngestionRun)
            .order_by(IngestionRun.started_at.desc())
            .limit(limit)
        )
    )
    sources = {
        source.id: source
        for source in db.scalars(select(JobSource))
    }
    return [
        {
            "id": run.id,
            "source_id": run.source_id,
            "source_slug": sources[run.source_id].slug if run.source_id in sources else None,
            "source_name": sources[run.source_id].display_name if run.source_id in sources else None,
            "status": run.status,
            "fetched_count": run.fetched_count,
            "upserted_count": run.upserted_count,
            "error_count": run.error_count,
            "message": run.message,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
        }
        for run in runs
    ]
