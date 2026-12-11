"""Personalized application document checklist endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.connection import get_db
from app.models.checklist import ApplicationChecklist
from app.models.user import User
from app.schemas.checklist import (
    ChecklistCreateRequest,
    ChecklistOut,
    ChecklistUpdateRequest,
)
from app.services.checklist_service import (
    create_or_get_checklist,
    to_checklist_out,
    update_checklist,
)

router = APIRouter(prefix="/checklists", tags=["Checklists"])


@router.post("", response_model=ChecklistOut, status_code=status.HTTP_201_CREATED)
def create_checklist(
    payload: ChecklistCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate and save a scheme-specific document checklist for the logged-in citizen."""
    return create_or_get_checklist(
        db=db,
        user_id=current_user.id,
        scheme_id=payload.scheme_id,
        notes=payload.notes,
    )


@router.get("", response_model=List[ChecklistOut])
def list_checklists(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all saved application checklists for the current user."""
    rows = (
        db.query(ApplicationChecklist)
        .filter(ApplicationChecklist.user_id == current_user.id)
        .order_by(ApplicationChecklist.updated_at.desc())
        .all()
    )
    return [to_checklist_out(c) for c in rows]


@router.patch("/{checklist_id}", response_model=ChecklistOut)
def patch_checklist(
    checklist_id: int,
    payload: ChecklistUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update document completion state and recalculate checklist progress."""
    return update_checklist(
        db=db,
        user_id=current_user.id,
        checklist_id=checklist_id,
        items=payload.items,
        notes=payload.notes,
    )


@router.delete("/{checklist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_checklist(
    checklist_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a saved checklist owned by the authenticated user."""
    row = (
        db.query(ApplicationChecklist)
        .filter(
            ApplicationChecklist.id == checklist_id,
            ApplicationChecklist.user_id == current_user.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Checklist not found.",
        )
    db.delete(row)
    db.commit()
