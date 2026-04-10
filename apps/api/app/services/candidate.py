from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.candidate import CandidateDocument, CandidateFact, CandidateProfile
from app.models.user import User
from app.schemas.candidate import CandidateProfileUpdate
from app.services.storage import StorageService
from app.utils import sha256_text


def _extract_resume_facts(text: str) -> list[dict]:
    facts: list[dict] = []
    lines = [line.strip(" -*") for line in text.splitlines() if line.strip()]
    for line in lines[:25]:
        lower = line.lower()
        if any(word in lower for word in ("python", "sql", "react", "fastapi", "aws", "docker")):
            facts.append({"fact_type": "skill", "subject": line[:140], "value_text": line, "value_json": {"line": line}, "confidence": 0.85})
        elif any(word in lower for word in ("engineer", "developer", "manager", "analyst")):
            facts.append({"fact_type": "role", "subject": line[:140], "value_text": line, "value_json": {"line": line}, "confidence": 0.8})
        elif any(ch.isdigit() for ch in line):
            facts.append({"fact_type": "achievement", "subject": line[:140], "value_text": line, "value_json": {"line": line}, "confidence": 0.78})
    return facts[:16]


class CandidateService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.storage = StorageService()

    def get_or_create_profile(self, user: User) -> CandidateProfile:
        profile = self.db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
        if profile:
            return profile
        profile = CandidateProfile(user_id=user.id, headline=f"{user.full_name or 'Candidate'} profile")
        self.db.add(profile)
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def update_profile(self, user: User, payload: CandidateProfileUpdate) -> CandidateProfile:
        profile = self.get_or_create_profile(user)
        existing_style = dict(profile.style_profile or {})
        for field, value in payload.model_dump().items():
            if field == "style_profile":
                continue
            setattr(profile, field, value)
        profile.style_profile = {
            "default_resume_tone": "confident",
            "cover_letter_tone": "concise",
            "llm_provider": existing_style.get("llm_provider", "mock"),
            "llm_model": existing_style.get("llm_model"),
            **existing_style,
            **(payload.style_profile or {}),
        }
        self.db.commit()
        self.db.refresh(profile)
        return profile

    def list_facts(self, profile_id: str) -> list[CandidateFact]:
        return list(self.db.scalars(select(CandidateFact).where(CandidateFact.profile_id == profile_id).order_by(CandidateFact.created_at.desc())))

    def list_documents(self, profile_id: str) -> list[CandidateDocument]:
        return list(
            self.db.scalars(
                select(CandidateDocument)
                .where(CandidateDocument.profile_id == profile_id)
                .order_by(CandidateDocument.is_active.desc(), CandidateDocument.created_at.desc())
            )
        )

    def create_document(self, *, profile_id: str, filename: str, label: str | None, mime_type: str, storage_key: str, parsed_text: str) -> CandidateDocument:
        existing = self.list_documents(profile_id)
        for item in existing:
            item.is_active = False
        document = CandidateDocument(
            profile_id=profile_id,
            doc_type="resume",
            filename=filename,
            label=label or filename,
            mime_type=mime_type,
            storage_key=storage_key,
            parsed_text=parsed_text,
            sha256=sha256_text(parsed_text),
            is_active=True,
        )
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        self._replace_resume_facts(profile_id=profile_id, document=document)
        return document

    def get_document(self, profile_id: str, document_id: str) -> CandidateDocument | None:
        document = self.db.get(CandidateDocument, document_id)
        if not document or document.profile_id != profile_id:
            return None
        return document

    def latest_resume_text(self, profile_id: str, document_id: str | None = None) -> str | None:
        document = self.get_active_document(profile_id, document_id)
        return document.parsed_text if document else None

    def get_active_document(self, profile_id: str, document_id: str | None = None) -> CandidateDocument | None:
        if document_id:
            return self.get_document(profile_id, document_id)
        return self.db.scalar(
            select(CandidateDocument)
            .where(CandidateDocument.profile_id == profile_id, CandidateDocument.doc_type == "resume", CandidateDocument.is_active.is_(True))
            .order_by(CandidateDocument.created_at.desc())
        ) or self.db.scalar(
            select(CandidateDocument)
            .where(CandidateDocument.profile_id == profile_id, CandidateDocument.doc_type == "resume")
            .order_by(CandidateDocument.created_at.desc())
        )

    def update_document(self, *, profile_id: str, document_id: str, label: str | None = None, is_active: bool | None = None) -> CandidateDocument:
        document = self.get_document(profile_id, document_id)
        if not document:
            raise ValueError("Document not found")
        if label is not None:
            document.label = label
        if is_active:
            for item in self.list_documents(profile_id):
                item.is_active = item.id == document.id
            self._replace_resume_facts(profile_id=profile_id, document=document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def delete_document(self, *, profile_id: str, document_id: str) -> None:
        document = self.get_document(profile_id, document_id)
        if not document:
            raise ValueError("Document not found")
        was_active = document.is_active
        self.db.execute(delete(CandidateFact).where(CandidateFact.source_document_id == document.id))
        self.db.delete(document)
        self.db.commit()
        self.storage.delete_object(document.storage_key)
        remaining = self.list_documents(profile_id)
        if was_active and remaining:
            newest = remaining[0]
            newest.is_active = True
            self.db.commit()
            self._replace_resume_facts(profile_id=profile_id, document=newest)
        elif was_active:
            self.db.execute(delete(CandidateFact).where(CandidateFact.profile_id == profile_id))
            self.db.commit()

    def _replace_resume_facts(self, *, profile_id: str, document: CandidateDocument) -> None:
        self.db.execute(delete(CandidateFact).where(CandidateFact.profile_id == profile_id))
        for fact in _extract_resume_facts(document.parsed_text or ""):
            self.db.add(CandidateFact(profile_id=profile_id, source_document_id=document.id, **fact))
        self.db.commit()
