from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class PresignUploadRequest(BaseModel):
    filename: str
    content_type: str
    label: str | None = None


class PresignUploadResponse(BaseModel):
    upload_session_id: str
    key: str
    put_url: str
    expires_in: int


class CompleteUploadRequest(BaseModel):
    upload_session_id: str


class UploadSessionOut(BaseModel):
    id: str
    key: str
    filename: str
    content_type: str
    status: str
    created_at: datetime
    completed_at: datetime | None = None
