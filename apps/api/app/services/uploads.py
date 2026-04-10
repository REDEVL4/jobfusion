from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.auth import UploadSession
from app.services.candidate import CandidateService
from app.services.storage import StorageService
from app.utils import utc_now


class UploadService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.storage = StorageService()

    def create_presigned_resume_upload(self, *, user_id: str, profile_id: str, filename: str, content_type: str, label: str | None = None) -> tuple[UploadSession, str]:
        key = self.storage.make_key(user_id, "resumes", filename)
        session = UploadSession(
            user_id=user_id,
            profile_id=profile_id,
            key=key,
            filename=filename,
            label=label,
            content_type=content_type,
            status="pending",
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        put_url = self.storage.presigned_put_url(key=key, content_type=content_type, upload_session_id=session.id)
        return session, put_url

    def write_local_upload(self, *, upload_session_id: str, content: bytes) -> UploadSession:
        session = self.db.get(UploadSession, upload_session_id)
        if not session:
            raise ValueError("Upload session not found")
        self.storage.write_bytes(session.key, content)
        session.status = "uploaded"
        session.completed_at = utc_now()
        self.db.commit()
        self.db.refresh(session)
        return session

    def complete_upload(self, *, upload_session_id: str, user_id: str) -> UploadSession:
        session = self.db.get(UploadSession, upload_session_id)
        if not session or session.user_id != user_id:
            raise ValueError("Upload session not found")
        if not self.storage.object_exists(session.key):
            raise ValueError("Object not found in storage")
        if session.status != "uploaded":
            session.status = "uploaded"
            session.completed_at = utc_now()
        parsed_text = self.storage.read_document_text(key=session.key, mime_type=session.content_type, filename=session.filename)
        CandidateService(self.db).create_document(
            profile_id=session.profile_id,
            filename=session.filename,
            label=session.label,
            mime_type=session.content_type,
            storage_key=session.key,
            parsed_text=parsed_text,
        )
        self.db.commit()
        self.db.refresh(session)
        return session
