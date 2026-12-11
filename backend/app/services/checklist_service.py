"""Personalized document checklist generation and progress tracking service."""

from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.checklist import ApplicationChecklist
from app.models.scheme import RequiredDocument, Scheme
from app.schemas.checklist import ChecklistItemSchema, ChecklistOut


def _compute_progress(items: List[Dict[str, Any]]) -> float:
    if not items:
        return 0.0
    completed = sum(1 for item in items if item.get("completed"))
    return round((completed / len(items)) * 100.0, 1)


def to_checklist_out(checklist: ApplicationChecklist, scheme: Optional[Scheme] = None) -> ChecklistOut:
    """Hydrate ChecklistOut schema with parent scheme display fields."""
    sch = scheme or checklist.scheme
    return ChecklistOut(
        id=checklist.id,
        user_id=checklist.user_id,
        scheme_id=checklist.scheme_id,
        scheme_name=sch.name if sch else None,
        scheme_name_hi=sch.name_hi if sch else None,
        official_url=sch.official_url if sch else None,
        application_process=sch.application_process if sch else [],
        items=[ChecklistItemSchema(**item) for item in (checklist.items or [])],
        progress=checklist.progress,
        notes=checklist.notes,
        created_at=checklist.created_at,
        updated_at=checklist.updated_at,
    )


def create_or_get_checklist(
    db: Session,
    user_id: int,
    scheme_id: str,
    notes: Optional[str] = None,
) -> ChecklistOut:
    """Create a personalized document checklist from verified RequiredDocument rows."""
    scheme = db.query(Scheme).filter(Scheme.id == scheme_id).first()
    if not scheme:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scheme '{scheme_id}' not found.",
        )

    existing = (
        db.query(ApplicationChecklist)
        .filter(
            ApplicationChecklist.user_id == user_id,
            ApplicationChecklist.scheme_id == scheme_id,
        )
        .first()
    )
    if existing:
        if notes is not None:
            existing.notes = notes
            db.commit()
            db.refresh(existing)
        return to_checklist_out(existing, scheme)

    docs = (
        db.query(RequiredDocument)
        .filter(RequiredDocument.scheme_id == scheme_id)
        .order_by(RequiredDocument.is_mandatory.desc(), RequiredDocument.id.asc())
        .all()
    )

    items = [
        {
            "document_id": doc.id,
            "document_name": doc.document_name,
            "document_name_hi": doc.document_name_hi,
            "description": doc.description,
            "is_mandatory": doc.is_mandatory,
            "condition_note": doc.condition_note,
            "completed": False,
        }
        for doc in docs
    ]

    checklist = ApplicationChecklist(
        user_id=user_id,
        scheme_id=scheme_id,
        items=items,
        progress=0.0,
        notes=notes,
    )
    db.add(checklist)
    db.commit()
    db.refresh(checklist)
    return to_checklist_out(checklist, scheme)


def update_checklist(
    db: Session,
    user_id: int,
    checklist_id: int,
    items: Optional[List[ChecklistItemSchema]] = None,
    notes: Optional[str] = None,
) -> ChecklistOut:
    """Update checklist completion items and recalculate progress."""
    checklist = (
        db.query(ApplicationChecklist)
        .filter(
            ApplicationChecklist.id == checklist_id,
            ApplicationChecklist.user_id == user_id,
        )
        .first()
    )
    if not checklist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Checklist not found.",
        )

    if items is not None:
        serialized = [item.model_dump() for item in items]
        checklist.items = serialized
        checklist.progress = _compute_progress(serialized)
    if notes is not None:
        checklist.notes = notes

    db.commit()
    db.refresh(checklist)
    return to_checklist_out(checklist)
