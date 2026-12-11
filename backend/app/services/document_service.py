"""Document validation and upload management service."""

import re
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.scheme import RequiredDocument, SchemeDocument

SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


async def save_validated_pdf(upload: UploadFile) -> Path:
    """Validate uploaded PDF extension, magic bytes, and size limit before saving."""
    settings = get_settings()
    filename = upload.filename or "document.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files (.pdf) are supported for upload.",
        )

    content = await upload.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )
    if not content[:5].startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file signature. Please upload a valid PDF document.",
        )

    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = SAFE_FILENAME_RE.sub("_", Path(filename).name)
    target = upload_dir / safe_name
    if target.exists():
        stem = target.stem
        suffix = target.suffix
        counter = 1
        while (upload_dir / f"{stem}_{counter}{suffix}").exists():
            counter += 1
        target = upload_dir / f"{stem}_{counter}{suffix}"

    target.write_bytes(content)
    return target


def get_scheme_required_documents(db: Session, scheme_id: str) -> List[RequiredDocument]:
    """Retrieve verified required documents for a scheme."""
    return (
        db.query(RequiredDocument)
        .filter(RequiredDocument.scheme_id == scheme_id)
        .order_by(RequiredDocument.is_mandatory.desc(), RequiredDocument.id.asc())
        .all()
    )


def list_ingested_documents(db: Session, scheme_id: Optional[str] = None) -> List[SchemeDocument]:
    """List documents indexed in ChromaDB."""
    q = db.query(SchemeDocument)
    if scheme_id:
        q = q.filter(SchemeDocument.scheme_id == scheme_id)
    return q.order_by(SchemeDocument.created_at.desc()).all()
