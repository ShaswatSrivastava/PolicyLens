"""RAG Document Upload and Ingestion Pydantic schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class SchemeDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    scheme_id: Optional[str] = None
    document_name: str
    source_url: str
    content_hash: str
    chunk_count: int
    language: str
    last_verified_at: datetime
    created_at: datetime


class IngestTextRequest(BaseModel):
    scheme_id: Optional[str] = Field(default=None, max_length=64)
    document_name: str = Field(min_length=2, max_length=255)
    source_url: str = Field(min_length=5, max_length=500)
    content: str = Field(min_length=20)
    language: str = Field(default="en", pattern="^(en|hi|bi)$")


class IngestResultOut(BaseModel):
    status: str  # "ingested" | "duplicate_skipped"
    document_id: Optional[int] = None
    document_name: str
    chunk_count: int
    content_hash: str
    message: str
