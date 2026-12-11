"""Required documents and RAG PDF/Text ingestion endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.connection import get_db
from app.models.scheme import Scheme
from app.models.user import User
from app.schemas.document import IngestResultOut, IngestTextRequest, SchemeDocumentOut
from app.schemas.scheme import RequiredDocumentOut
from app.services.document_service import (
    get_scheme_required_documents,
    list_ingested_documents,
    save_validated_pdf,
)
from app.services.rag_service import RAGService

router = APIRouter(tags=["Documents & RAG"])


@router.get("/schemes/{scheme_id}/documents", response_model=List[RequiredDocumentOut])
def get_required_documents_for_scheme(scheme_id: str, db: Session = Depends(get_db)):
    """Return verified required documents for a specific government scheme."""
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scheme '{scheme_id}' not found.",
        )
    docs = get_scheme_required_documents(db, scheme_id)
    return [RequiredDocumentOut.model_validate(d) for d in docs]


@router.get("/documents", response_model=List[SchemeDocumentOut])
def list_rag_documents(
    scheme_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """List verified official documents currently indexed in ChromaDB."""
    docs = list_ingested_documents(db, scheme_id=scheme_id)
    return [SchemeDocumentOut.model_validate(d) for d in docs]


@router.post("/documents/upload", response_model=IngestResultOut, status_code=status.HTTP_201_CREATED)
async def upload_scheme_pdf(
    file: UploadFile = File(...),
    document_name: str = Form(...),
    source_url: str = Form(...),
    scheme_id: Optional[str] = Form(default=None),
    language: str = Form(default="en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a verified government scheme PDF, validate it, and ingest into ChromaDB."""
    if scheme_id:
        scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
        if not scheme:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Scheme '{scheme_id}' not found.",
            )

    saved_path = await save_validated_pdf(file)
    rag = RAGService()
    try:
        result = rag.ingest_pdf(
            db=db,
            file_path=saved_path,
            document_name=document_name.strip(),
            source_url=source_url.strip(),
            scheme_id=scheme_id,
            language=language,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return IngestResultOut(**result)


@router.post("/documents/ingest", response_model=IngestResultOut, status_code=status.HTTP_201_CREATED)
def ingest_scheme_text(
    payload: IngestTextRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ingest verified scheme text directly into the ChromaDB knowledge base."""
    if payload.scheme_id:
        scheme = db.query(Scheme).filter(Scheme.id == payload.scheme_id).first()
        if not scheme:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Scheme '{payload.scheme_id}' not found.",
            )
    rag = RAGService()
    result = rag.ingest_text(
        db=db,
        content=payload.content,
        document_name=payload.document_name.strip(),
        source_url=payload.source_url.strip(),
        scheme_id=payload.scheme_id,
        language=payload.language,
    )
    return IngestResultOut(**result)
