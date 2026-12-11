"""Document checklist Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChecklistItemSchema(BaseModel):
    document_id: int
    document_name: str
    document_name_hi: str
    description: str
    is_mandatory: bool
    condition_note: Optional[str] = None
    completed: bool = False


class ChecklistCreateRequest(BaseModel):
    scheme_id: str = Field(min_length=2, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=1000)


class ChecklistUpdateRequest(BaseModel):
    items: Optional[List[ChecklistItemSchema]] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class ChecklistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    scheme_id: str
    scheme_name: Optional[str] = None
    scheme_name_hi: Optional[str] = None
    official_url: Optional[str] = None
    application_process: List[str] = []
    items: List[ChecklistItemSchema]
    progress: float
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
