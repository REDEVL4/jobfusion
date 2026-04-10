from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models.application import Application
from app.schemas.applications import ApplicationCreate, ApplicationEventCreate, ApplicationEventOut, ApplicationOut, ApplicationUpdate
from app.services.applications import ApplicationService

router = APIRouter(prefix="/v1/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationOut])
def list_applications(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return ApplicationService(db).list_for_user_out(current_user.id)


@router.post("", response_model=ApplicationOut)
def create_application(payload: ApplicationCreate, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    application = ApplicationService(db).create(user_id=current_user.id, payload=payload)
    return ApplicationService(db).serialize(application)


@router.patch("/{application_id}", response_model=ApplicationOut)
def update_application(application_id: str, payload: ApplicationUpdate, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        application = ApplicationService(db).update(application_id=application_id, user_id=current_user.id, payload=payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApplicationService(db).serialize(application)


@router.post("/{application_id}/events", response_model=ApplicationEventOut)
def add_event(application_id: str, payload: ApplicationEventCreate, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    application = db.get(Application, application_id)
    if not application or application.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Application not found")
    event = ApplicationService(db).add_event(application_id, payload)
    return ApplicationEventOut.model_validate(event, from_attributes=True)


@router.get("/{application_id}/events", response_model=list[ApplicationEventOut])
def list_events(application_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    application = db.get(Application, application_id)
    if not application or application.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Application not found")
    events = ApplicationService(db).list_events(application_id)
    return [ApplicationEventOut.model_validate(item, from_attributes=True) for item in events]
