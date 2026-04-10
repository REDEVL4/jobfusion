from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import get_current_user
from app.schemas.upload import CompleteUploadRequest, PresignUploadRequest, PresignUploadResponse, UploadSessionOut
from app.services.candidate import CandidateService
from app.services.uploads import UploadService

router = APIRouter(prefix="/v1/uploads", tags=["uploads"])

ALLOWED = {
    "application/msword",
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "text/plain",
    "application/octet-stream",
}


@router.post("/presign", response_model=PresignUploadResponse)
def presign_upload(payload: PresignUploadRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    normalized_type = payload.content_type or "application/octet-stream"
    if normalized_type not in ALLOWED:
        raise HTTPException(status_code=400, detail="Unsupported file type")
    profile = CandidateService(db).get_or_create_profile(current_user)
    upload_session, put_url = UploadService(db).create_presigned_resume_upload(
        user_id=current_user.id,
        profile_id=profile.id,
        filename=payload.filename,
        content_type=normalized_type,
        label=payload.label,
    )
    return PresignUploadResponse(upload_session_id=upload_session.id, key=upload_session.key, put_url=put_url, expires_in=settings.S3_PRESIGNED_TTL_SECONDS)


@router.put("/local/{upload_session_id}", status_code=status.HTTP_204_NO_CONTENT)
def local_upload(upload_session_id: str, body: bytes = Body(...), db: Session = Depends(get_db)):
    try:
        UploadService(db).write_local_upload(upload_session_id=upload_session_id, content=body)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/complete", response_model=UploadSessionOut)
def complete_upload(payload: CompleteUploadRequest, current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        session = UploadService(db).complete_upload(upload_session_id=payload.upload_session_id, user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return UploadSessionOut.model_validate(session, from_attributes=True)
