from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.auth import JobTask
from app.utils import utc_now


class TaskService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create_task(self, *, user_id: str, task_type: str, input_json: dict) -> JobTask:
        task = JobTask(user_id=user_id, task_type=task_type, input_json=input_json, status="queued")
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def mark_running(self, task: JobTask) -> None:
        task.status = "running"
        self.db.commit()

    def mark_complete(self, task: JobTask, output_json: dict) -> None:
        task.status = "completed"
        task.output_json = output_json
        task.completed_at = utc_now()
        self.db.commit()

    def mark_failed(self, task: JobTask, message: str) -> None:
        task.status = "failed"
        task.error_text = message
        task.completed_at = utc_now()
        self.db.commit()

    def get_task(self, task_id: str, user_id: str) -> JobTask | None:
        task = self.db.get(JobTask, task_id)
        if not task or task.user_id != user_id:
            return None
        return task

