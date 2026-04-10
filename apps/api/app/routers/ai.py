from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.celery_app import celery_app
from app.db import get_db
from app.deps import get_current_user
from app.models.job import Job
from app.schemas.ai import AsyncTaskOut, CoverLetterRequest, MatchJobRequest, MatchResultOut, ResumeTailorRequest
from app.services.ai import AIService
from app.services.candidate import CandidateService
from app.services.tasks import TaskService

router = APIRouter(prefix="/v1/ai", tags=["ai"])


@router.post("/match-job", response_model=MatchResultOut)
def match_job(payload: MatchJobRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    job = db.get(Job, payload.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return AIService(db).match_job(user_id=current_user.id, profile_id=profile.id, job=job)


@router.post("/tailor-resume", status_code=status.HTTP_202_ACCEPTED)
def tailor_resume(payload: ResumeTailorRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    if profile.id != payload.profile_id:
        raise HTTPException(status_code=404, detail="Profile not found")
    job = db.get(Job, payload.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if not CandidateService(db).latest_resume_text(profile.id, payload.document_id):
        raise HTTPException(status_code=400, detail="Upload a resume first")

    task_service = TaskService(db)
    task = task_service.create_task(
        user_id=current_user.id,
        task_type="resume_tailor",
        input_json={
            "profile_id": profile.id,
            "job_id": payload.job_id,
            "document_id": payload.document_id,
            "style": payload.style,
            "target_length": payload.target_length,
        },
    )
    result = celery_app.send_task(
        "resume.tailor",
        kwargs={
            "job_task_id": task.id,
            "user_id": current_user.id,
            "profile_id": profile.id,
            "job_id": payload.job_id,
            "document_id": payload.document_id,
            "style": payload.style,
            "target_length": payload.target_length,
        },
    )
    task.celery_task_id = result.id
    db.commit()
    db.refresh(task)
    return {"task_id": task.id, "celery_task_id": result.id, "status": task.status}


@router.post("/generate-cover-letter", status_code=status.HTTP_202_ACCEPTED)
def generate_cover_letter(payload: CoverLetterRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    if profile.id != payload.profile_id:
        raise HTTPException(status_code=404, detail="Profile not found")
    job = db.get(Job, payload.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    task_service = TaskService(db)
    task = task_service.create_task(
        user_id=current_user.id,
        task_type="cover_letter",
        input_json={"profile_id": profile.id, "job_id": payload.job_id, "document_id": payload.document_id, "tone": payload.tone},
    )
    result = celery_app.send_task(
        "cover-letter.generate",
        kwargs={
            "job_task_id": task.id,
            "user_id": current_user.id,
            "profile_id": profile.id,
            "job_id": payload.job_id,
            "document_id": payload.document_id,
            "tone": payload.tone,
        },
    )
    task.celery_task_id = result.id
    db.commit()
    db.refresh(task)
    return {"task_id": task.id, "celery_task_id": result.id, "status": task.status}


@router.get("/tasks/{task_id}", response_model=AsyncTaskOut)
def get_task(task_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    task = TaskService(db).get_task(task_id, current_user.id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return AsyncTaskOut.model_validate(task, from_attributes=True)
