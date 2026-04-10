from __future__ import annotations

from app.celery_app import celery_app
from app.db import SessionLocal
from app.models.auth import JobTask
from app.models.job import Job
from app.services.ai import AIService
from app.services.tasks import TaskService


@celery_app.task(name="resume.tailor")
def tailor_resume_task(job_task_id: str, user_id: str, profile_id: str, job_id: str, style: str, target_length: str, document_id: str | None = None) -> dict:
    db = SessionLocal()
    try:
        task = db.get(JobTask, job_task_id)
        job = db.get(Job, job_id)
        if not task or not job:
            raise RuntimeError("Task or job not found")
        task_service = TaskService(db)
        task_service.mark_running(task)
        output = AIService(db).create_resume_generation(
            user_id=user_id,
            profile_id=profile_id,
            job=job,
            style=style,
            target_length=target_length,
            document_id=document_id,
        )
        task_service.mark_complete(task, output)
        return output
    except Exception as exc:
        if "task" in locals() and task:
            TaskService(db).mark_failed(task, str(exc))
        raise
    finally:
        db.close()


@celery_app.task(name="cover-letter.generate")
def generate_cover_letter_task(job_task_id: str, user_id: str, profile_id: str, job_id: str, tone: str, document_id: str | None = None) -> dict:
    db = SessionLocal()
    try:
        task = db.get(JobTask, job_task_id)
        job = db.get(Job, job_id)
        if not task or not job:
            raise RuntimeError("Task or job not found")
        task_service = TaskService(db)
        task_service.mark_running(task)
        output = AIService(db).create_cover_letter_generation(
            user_id=user_id,
            profile_id=profile_id,
            job=job,
            tone=tone,
            document_id=document_id,
        )
        task_service.mark_complete(task, output)
        return output
    except Exception as exc:
        if "task" in locals() and task:
            TaskService(db).mark_failed(task, str(exc))
        raise
    finally:
        db.close()
