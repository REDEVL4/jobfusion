from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.application import Application, ApplicationDocument, ApplicationEvent
from app.models.job import Job
from app.schemas.applications import (
    ApplicationCreate,
    ApplicationDocumentOut,
    ApplicationEventCreate,
    ApplicationOut,
    ApplicationUpdate,
)
from app.utils import utc_now


class ApplicationService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_for_user(self, user_id: str) -> list[Application]:
        return list(self.db.scalars(select(Application).where(Application.user_id == user_id).order_by(Application.updated_at.desc())))

    def list_for_user_out(self, user_id: str) -> list[ApplicationOut]:
        items = self.list_for_user(user_id)
        return [self.serialize(item) for item in items]

    def create(self, *, user_id: str, payload: ApplicationCreate) -> Application:
        application = Application(
            user_id=user_id,
            job_id=payload.job_id,
            status=payload.status,
            notes=payload.notes,
            reminder_at=payload.reminder_at,
        )
        self.db.add(application)
        self.db.commit()
        self.db.refresh(application)
        self.add_event(application.id, ApplicationEventCreate(event_type="application.created", payload={"status": payload.status}))
        if payload.reminder_at:
            self.add_event(
                application.id,
                ApplicationEventCreate(event_type="application.reminder_set", payload={"reminder_at": payload.reminder_at.isoformat()}),
            )
        return application

    def update(self, *, application_id: str, user_id: str, payload: ApplicationUpdate) -> Application:
        application = self.db.get(Application, application_id)
        if not application or application.user_id != user_id:
            raise ValueError("Application not found")
        old_status = application.status
        if payload.status is not None:
            application.status = payload.status
            if payload.status == "applied" and not application.applied_at:
                application.applied_at = utc_now()
        if payload.notes is not None:
            application.notes = payload.notes
        if payload.reminder_at is not None:
            application.reminder_at = payload.reminder_at
        self.db.commit()
        self.db.refresh(application)
        if payload.status and payload.status != old_status:
            self.add_event(application.id, ApplicationEventCreate(event_type="application.status_changed", payload={"from": old_status, "to": payload.status}))
        if payload.reminder_at is not None:
            self.add_event(
                application.id,
                ApplicationEventCreate(event_type="application.reminder_set", payload={"reminder_at": payload.reminder_at.isoformat()}),
            )
        return application

    def add_event(self, application_id: str, payload: ApplicationEventCreate) -> ApplicationEvent:
        event = ApplicationEvent(application_id=application_id, event_type=payload.event_type, payload=payload.payload)
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def list_events(self, application_id: str) -> list[ApplicationEvent]:
        return list(self.db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == application_id).order_by(ApplicationEvent.created_at.desc())))

    def list_documents(self, application_id: str) -> list[ApplicationDocument]:
        return list(
            self.db.scalars(
                select(ApplicationDocument)
                .where(ApplicationDocument.application_id == application_id)
                .order_by(ApplicationDocument.doc_type.asc(), ApplicationDocument.version_no.desc(), ApplicationDocument.created_at.desc())
            )
        )

    def serialize(self, application: Application) -> ApplicationOut:
        job = self.db.get(Job, application.job_id)
        documents = [
            ApplicationDocumentOut.model_validate(document, from_attributes=True)
            for document in self.list_documents(application.id)
        ]
        return ApplicationOut(
            id=application.id,
            job_id=application.job_id,
            job_title=job.title if job else None,
            company_name=job.company_name if job else None,
            status=application.status,
            source_apply_mode=application.source_apply_mode,
            applied_at=application.applied_at,
            reminder_at=application.reminder_at,
            notes=application.notes,
            created_at=application.created_at,
            updated_at=application.updated_at,
            documents=documents,
        )

    def attach_generation_document(self, *, user_id: str, job_id: str, doc_type: str, generation_id: str) -> ApplicationDocument | None:
        application = self.db.scalar(
            select(Application)
            .where(Application.user_id == user_id, Application.job_id == job_id)
            .order_by(Application.updated_at.desc())
        )
        if not application:
            return None

        latest = self.db.scalar(
            select(ApplicationDocument)
            .where(ApplicationDocument.application_id == application.id, ApplicationDocument.doc_type == doc_type)
            .order_by(ApplicationDocument.version_no.desc())
        )
        version_no = (latest.version_no if latest else 0) + 1
        document = ApplicationDocument(
            application_id=application.id,
            doc_type=doc_type,
            generation_id=generation_id,
            storage_key=f"generated/{generation_id}.json",
            format="json",
            version_no=version_no,
        )
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        self.add_event(
            application.id,
            ApplicationEventCreate(
                event_type="application.document_generated",
                payload={"doc_type": doc_type, "version_no": version_no, "generation_id": generation_id},
            ),
        )
        return document
