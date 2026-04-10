from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree
from urllib.parse import urlparse

import boto3
from pypdf import PdfReader

from app.config import settings
from app.utils import ensure_dir


class StorageService:
    def __init__(self) -> None:
        self.base_dir = ensure_dir(settings.local_storage_dir)
        self.using_s3 = bool(settings.S3_ENDPOINT_URL)

    def _client(self):
        return boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            region_name=settings.S3_REGION,
            use_ssl=settings.S3_USE_SSL,
        )

    def make_key(self, user_id: str, folder: str, filename: str) -> str:
        return f"{user_id}/{folder}/{filename}"

    def local_path(self, key: str) -> Path:
        path = self.base_dir / key
        ensure_dir(path.parent)
        return path

    def presigned_put_url(self, *, key: str, content_type: str, upload_session_id: str) -> str:
        if settings.APP_ENV == "dev":
            return f"{settings.API_PUBLIC_URL}{settings.API_PREFIX}/v1/uploads/local/{upload_session_id}"
        if self.using_s3:
            client = self._client()
            url = client.generate_presigned_url(
                "put_object",
                Params={"Bucket": settings.S3_BUCKET, "Key": key, "ContentType": content_type},
                ExpiresIn=settings.S3_PRESIGNED_TTL_SECONDS,
            )
            if settings.S3_PUBLIC_ENDPOINT_URL and settings.S3_ENDPOINT_URL:
                internal = urlparse(settings.S3_ENDPOINT_URL)
                public = urlparse(settings.S3_PUBLIC_ENDPOINT_URL)
                internal_origin = f"{internal.scheme}://{internal.netloc}"
                public_origin = f"{public.scheme}://{public.netloc}"
                return url.replace(internal_origin, public_origin, 1)
            return url
        return f"{settings.API_PUBLIC_URL}{settings.API_PREFIX}/v1/uploads/local/{upload_session_id}"

    def object_exists(self, key: str) -> bool:
        if self.using_s3:
            client = self._client()
            try:
                client.head_object(Bucket=settings.S3_BUCKET, Key=key)
                return True
            except Exception:
                return False
        return self.local_path(key).exists()

    def delete_object(self, key: str) -> None:
        if self.using_s3:
            client = self._client()
            try:
                client.delete_object(Bucket=settings.S3_BUCKET, Key=key)
            except Exception:
                return
            return
        path = self.local_path(key)
        if path.exists():
            path.unlink()

    def write_bytes(self, key: str, content: bytes) -> None:
        if self.using_s3:
            client = self._client()
            client.put_object(Bucket=settings.S3_BUCKET, Key=key, Body=content)
            return
        self.local_path(key).write_bytes(content)

    def read_bytes(self, key: str) -> bytes:
        if self.using_s3:
            client = self._client()
            return client.get_object(Bucket=settings.S3_BUCKET, Key=key)["Body"].read()
        return self.local_path(key).read_bytes()

    def read_document_text(self, *, key: str, mime_type: str | None = None, filename: str | None = None) -> str:
        payload = self.read_bytes(key)
        lower_name = (filename or key).lower()
        normalized_type = (mime_type or "").lower()

        if normalized_type == "application/pdf" or lower_name.endswith(".pdf"):
            return self._extract_pdf_text(payload)
        if normalized_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" or lower_name.endswith(".docx"):
            return self._extract_docx_text(payload)
        if normalized_type in {"text/plain", "application/json"} or lower_name.endswith((".txt", ".md", ".json")):
            return self._sanitize_text(payload.decode("utf-8", errors="ignore"))

        return self._sanitize_text(payload.decode("utf-8", errors="ignore"))

    def _extract_pdf_text(self, payload: bytes) -> str:
        try:
            reader = PdfReader(BytesIO(payload))
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
            return self._sanitize_text(text)
        except Exception:
            return self._sanitize_text(payload.decode("utf-8", errors="ignore"))

    def _extract_docx_text(self, payload: bytes) -> str:
        try:
            import zipfile

            with zipfile.ZipFile(BytesIO(payload)) as archive:
                xml_payload = archive.read("word/document.xml")
            root = ElementTree.fromstring(xml_payload)
            parts = [node.text or "" for node in root.iter() if node.text]
            return self._sanitize_text("\n".join(parts))
        except Exception:
            return self._sanitize_text(payload.decode("utf-8", errors="ignore"))

    def _sanitize_text(self, value: str) -> str:
        return value.replace("\x00", "").strip()

    def read_text(self, key: str) -> str:
        return self._sanitize_text(self.read_bytes(key).decode("utf-8", errors="ignore"))
