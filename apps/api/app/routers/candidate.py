from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from fastapi import HTTPException

from app.schemas.candidate import CandidateDocumentOut, CandidateDocumentUpdate, CandidateFactOut, CandidateProfileOut, CandidateProfileUpdate
from app.services.candidate import CandidateService

router = APIRouter(prefix="/v1/profile", tags=["candidate"])


@router.get("", response_model=CandidateProfileOut)
def get_profile(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    return CandidateProfileOut.model_validate(profile, from_attributes=True)


@router.put("", response_model=CandidateProfileOut)
def update_profile(payload: CandidateProfileUpdate, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).update_profile(current_user, payload)
    return CandidateProfileOut.model_validate(profile, from_attributes=True)


@router.get("/facts", response_model=list[CandidateFactOut])
def get_facts(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    facts = CandidateService(db).list_facts(profile.id)
    return [CandidateFactOut.model_validate(item, from_attributes=True) for item in facts]


@router.get("/documents", response_model=list[CandidateDocumentOut])
def get_documents(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    documents = CandidateService(db).list_documents(profile.id)
    return [CandidateDocumentOut.model_validate(item, from_attributes=True) for item in documents]


@router.patch("/documents/{document_id}", response_model=CandidateDocumentOut)
def update_document(document_id: str, payload: CandidateDocumentUpdate, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    try:
        document = CandidateService(db).update_document(
            profile_id=profile.id,
            document_id=document_id,
            label=payload.label,
            is_active=payload.is_active,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return CandidateDocumentOut.model_validate(document, from_attributes=True)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: str, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    profile = CandidateService(db).get_or_create_profile(current_user)
    try:
        CandidateService(db).delete_document(profile_id=profile.id, document_id=document_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None
