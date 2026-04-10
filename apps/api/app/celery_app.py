from __future__ import annotations

from celery import Celery

from app.config import settings

celery_app = Celery("jobfusion", broker=settings.REDIS_URL, backend=settings.REDIS_URL)
celery_app.conf.update(
    include=["app.workers.resume_tasks"],
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
)
